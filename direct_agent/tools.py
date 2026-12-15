"""Pandas tools for the direct help desk agent (no NocoDB, no n8n).

`query_tickets` mirrors workflows/code/aggregate.js: same group_by options, same
output fields, same duration rule (issue_resolution_date minus issue_created,
rows with a missing or negative duration are excluded from duration stats).
`create_chart` builds a Chart.js (v4) config and renders it through QuickChart.
"""
import json
import math

import pandas as pd

GROUP_BYS = (
    "none", "issue_priority", "issue_type", "issue_proj", "issue_assignee",
    "issue_status", "issue_resolution", "month_created", "year_created",
)
TIME_GROUPS = ("month_created", "year_created")
CHART_TYPES = ("bar", "horizontalBar", "line", "pie", "doughnut")
QUICKCHART_URL = "https://quickchart.io/chart/create"
DAY_SECONDS = 86400.0
NOTE = ("Durations use issue_resolution_date minus issue_created; rows without a valid "
        "resolution date are excluded from duration stats and counted as unresolved.")

# tool argument -> CSV column (case-insensitive equality filters)
_EQ_FILTERS = {
    "priority": "issue_priority",
    "issue_type": "issue_type",
    "project": "issue_proj",
    "assignee": "issue_assignee",
    "status": "issue_status",
}
_PALETTE = ["#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F",
            "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC"]


# ---------------------------------------------------------------- data loading
def _to_dt(series):
    """Parse to naive UTC datetimes; anything unparseable becomes NaT."""
    return pd.to_datetime(series, errors="coerce", utc=True, format="mixed").dt.tz_localize(None)


def load_data(path):
    """Read the CSV (all columns as text) and add created, resolved and days columns."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    for col in ("issue_created", "issue_resolution_date"):
        if col not in df.columns:
            raise ValueError(f"column '{col}' not found in {path}; is this cleaned_issues.csv?")
    df["created"] = _to_dt(df["issue_created"])
    df["resolved"] = _to_dt(df["issue_resolution_date"])
    secs = (df["resolved"] - df["created"]).dt.total_seconds()
    df["days"] = (secs / DAY_SECONDS).where(secs >= 0)
    return df


# --------------------------------------------------------------------- helpers
def _r2(x):
    """Round half up to 2 decimals (same as Math.round(x*100)/100 in aggregate.js)."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return math.floor(float(x) * 100 + 0.5) / 100


def _iso(ts):
    return None if pd.isna(ts) else ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean_id(v):
    s = "" if pd.isna(v) else str(v)
    return s[:-2] if s.endswith(".0") else s


def _group_key(d, group_by):
    if group_by == "none":
        return pd.Series("ALL", index=d.index, dtype=object)
    if group_by == "month_created":
        return d["created"].dt.strftime("%Y-%m").fillna("missing")
    if group_by == "year_created":
        return d["created"].dt.strftime("%Y").fillna("missing")
    col = d[group_by]
    blank = col.isna() | (col.str.strip() == "")
    return col.mask(blank, "missing")


# ----------------------------------------------------------------- query tool
def query_tickets(df, group_by="none", top_n=20, priority=None, issue_type=None,
                  project=None, assignee=None, status=None,
                  created_from=None, created_to=None):
    """Filter, group and aggregate the whole table. Returns summary numbers, never raw rows."""
    group_by = (group_by or "none").strip()
    if group_by not in GROUP_BYS:
        return {"error": f"group_by must be one of {', '.join(GROUP_BYS)}; got '{group_by}'"}
    try:
        top_n = min(max(int(top_n if top_n is not None else 20), 1), 100)
    except (TypeError, ValueError):
        top_n = 20

    mask = pd.Series(True, index=df.index)
    used = []
    args = {"priority": priority, "issue_type": issue_type, "project": project,
            "assignee": assignee, "status": status}
    for arg, value in args.items():
        if value is None or str(value).strip() == "":
            continue
        col = _EQ_FILTERS[arg]
        mask &= df[col].str.strip().str.lower() == str(value).strip().lower()
        used.append(f"{col} = {value}")
    try:
        if created_from:
            lo = pd.Timestamp(created_from).normalize()
            mask &= df["created"] >= lo
        if created_to:
            hi = pd.Timestamp(created_to).normalize() + pd.Timedelta(days=1)
            mask &= df["created"] < hi
    except (ValueError, TypeError) as e:
        return {"error": f"invalid date (use YYYY-MM-DD): {e}"}
    if created_from or created_to:
        used.append(f"issue_created {created_from or '...'} to {created_to or '...'}")

    d = df[mask]
    n = len(d)
    key = _group_key(d, group_by)
    counts = key.groupby(key, sort=False).size()          # first-appearance order
    dur = d["days"].dropna()
    gdur = dur.groupby(key.loc[dur.index])
    g_avg, g_med, g_cnt = gdur.mean(), gdur.median(), gdur.size()

    out = [{
        "key": str(k),
        "count": int(c),
        "pct_of_total": _r2(c / n * 100) if n else None,
        "resolved_with_duration": int(g_cnt.get(k, 0)),
        "avg_resolution_days": _r2(g_avg.get(k)),
        "median_resolution_days": _r2(g_med.get(k)),
    } for k, c in counts.items()]
    if group_by in TIME_GROUPS:
        out.sort(key=lambda g: g["key"])                  # chronological, 'missing' last
    else:
        out.sort(key=lambda g: -g["count"])               # stable: ties keep first-appearance order
    distinct = len(out)
    if group_by not in TIME_GROUPS:
        out = out[:top_n]

    longest = dur.sort_values(ascending=False).head(10)
    id_col = "ticket_id" if "ticket_id" in d.columns else "id"
    return {
        "filter_used": "; ".join(used) if used else "(none: whole table)",
        "group_by": group_by,
        "total_rows_matched": int(n),
        "distinct_groups": distinct,
        "groups_returned": len(out),
        "groups": out,
        "unresolved_rows_no_resolution_date": int(d["resolved"].isna().sum()),
        "resolution_overall": {
            "rows_with_valid_duration": int(len(dur)),
            "avg_days": _r2(dur.mean()) if len(dur) else None,
            "median_days": _r2(dur.median()) if len(dur) else None,
            "max_days": _r2(dur.max()) if len(dur) else None,
        },
        "longest_10": [{
            "id": _clean_id(d.at[i, id_col]) if id_col in d.columns else None,
            "project": None if pd.isna(d.at[i, "issue_proj"]) else d.at[i, "issue_proj"],
            "priority": None if pd.isna(d.at[i, "issue_priority"]) else d.at[i, "issue_priority"],
            "days": _r2(v),
        } for i, v in longest.items()],
        "first_created": _iso(d["created"].min()) if n else None,
        "last_created": _iso(d["created"].max()) if n else None,
        "note": NOTE,
    }


# ----------------------------------------------------------------- chart tools
def build_chart_config(chart_type, title, labels, values, x_label=None, y_label=None,
                       dataset_label=None):
    """Chart.js v4 config from exactly the labels and values given."""
    if chart_type not in CHART_TYPES:
        raise ValueError(f"chart_type must be one of {', '.join(CHART_TYPES)}")
    labels = [str(x) for x in labels]
    try:
        values = [float(v) for v in values]
    except (TypeError, ValueError):
        raise ValueError("values must all be numbers")
    if any(not math.isfinite(v) for v in values):
        raise ValueError("values must be finite numbers")
    if len(labels) != len(values):
        raise ValueError(f"labels ({len(labels)}) and values ({len(values)}) must have the same length")
    values = [int(v) if v.is_integer() else v for v in values]
    if not labels:
        title = "NO DATA PROVIDED"

    circular = chart_type in ("pie", "doughnut")
    colors = [_PALETTE[i % len(_PALETTE)] for i in range(len(values))]
    dataset = {"label": dataset_label or title, "data": values}
    if circular:
        dataset["backgroundColor"] = colors
    elif chart_type == "line":
        dataset.update(borderColor=_PALETTE[0], backgroundColor=_PALETTE[0], fill=False, tension=0.2)
    else:
        dataset["backgroundColor"] = _PALETTE[0]

    options = {
        "responsive": True,
        "plugins": {"title": {"display": True, "text": title},
                    "legend": {"display": circular}},
    }
    if not circular:
        scales = {}
        if x_label:
            scales["x"] = {"title": {"display": True, "text": x_label}}
        if y_label:
            scales["y"] = {"title": {"display": True, "text": y_label}}
        if scales:
            options["scales"] = scales
    cfg = {"type": "bar" if chart_type == "horizontalBar" else chart_type,
           "data": {"labels": labels, "datasets": [dataset]},
           "options": options}
    if chart_type == "horizontalBar":
        cfg["options"]["indexAxis"] = "y"
    return cfg


def _default_post(url, payload):
    import requests
    return requests.post(url, json=payload, timeout=30)


def create_chart(chart_type, title, labels, values, x_label=None, y_label=None,
                 dataset_label=None, post=None):
    """Render a chart through QuickChart and return a Markdown image."""
    cfg = build_chart_config(chart_type, title, labels, values, x_label, y_label, dataset_label)
    payload = {"chart": cfg, "version": "4", "width": 800, "height": 450,
               "backgroundColor": "white", "format": "png"}
    resp = (post or _default_post)(QUICKCHART_URL, payload)
    if resp.status_code != 200:
        return {"error": f"QuickChart returned HTTP {resp.status_code}: {str(resp.text)[:200]}"}
    url = resp.json().get("url")
    if not url:
        return {"error": "QuickChart did not return a chart URL"}
    safe_title = cfg["options"]["plugins"]["title"]["text"].replace("[", "(").replace("]", ")")
    return {"url": url, "markdown": f"![{safe_title}]({url})"}


# ------------------------------------------------------------ tool definitions
TOOL_SCHEMAS = [
    {
        "name": "query_tickets",
        "description": (
            "Aggregate the whole help desk ticket table (optionally filtered) and return summary "
            "numbers: counts, percentages, resolution-time stats per group, the 10 slowest tickets "
            "and the date range. Never returns raw rows. Always call this before answering any "
            "question about the data."),
        "input_schema": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "enum": list(GROUP_BYS),
                             "description": "Column to group by; 'none' for overall totals."},
                "top_n": {"type": "integer", "description": "Groups to return (default 20, max 100). Ignored for month_created / year_created."},
                "priority": {"type": "string", "description": "Filter: issue_priority, case-insensitive (e.g. High, unknown)."},
                "issue_type": {"type": "string", "description": "Filter: issue_type, case-insensitive."},
                "project": {"type": "string", "description": "Filter: issue_proj, case-insensitive."},
                "assignee": {"type": "string", "description": "Filter: issue_assignee, case-insensitive (Unassigned is a real value)."},
                "status": {"type": "string", "description": "Filter: issue_status, case-insensitive."},
                "created_from": {"type": "string", "description": "Filter: issue_created on or after this date (YYYY-MM-DD)."},
                "created_to": {"type": "string", "description": "Filter: issue_created on or before this date (YYYY-MM-DD, whole day included)."},
            },
        },
    },
    {
        "name": "create_chart",
        "description": (
            "Draw a chart image from labels and values that you already got from query_tickets. "
            "Use only those exact numbers. Returns a Markdown image to show to the user."),
        "input_schema": {
            "type": "object",
            "properties": {
                "chart_type": {"type": "string", "enum": list(CHART_TYPES)},
                "title": {"type": "string"},
                "labels": {"type": "array", "items": {"type": "string"}},
                "values": {"type": "array", "items": {"type": "number"}},
                "x_label": {"type": "string"},
                "y_label": {"type": "string"},
                "dataset_label": {"type": "string"},
            },
            "required": ["chart_type", "title", "labels", "values"],
        },
    },
]


def run_tool(df, name, args):
    """Execute a tool call from the model. Errors are returned as data so the model can report them."""
    args = args or {}
    try:
        if name == "query_tickets":
            return query_tickets(df, **args)
        if name == "create_chart":
            return create_chart(**args)
        return {"error": f"unknown tool '{name}'"}
    except TypeError as e:
        return {"error": f"bad arguments for {name}: {e}"}
    except Exception as e:  # noqa: BLE001 - surfaced to the model, not hidden
        return {"error": f"{name} failed: {e}"}


if __name__ == "__main__":
    import sys
    data = load_data(sys.argv[1])
    print(json.dumps(query_tickets(data, group_by=sys.argv[2] if len(sys.argv) > 2 else "none"),
                     indent=2))
