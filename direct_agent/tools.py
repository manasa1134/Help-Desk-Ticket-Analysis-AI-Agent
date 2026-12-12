"""Data + chart tools for the direct-CSV Help Desk agent. No network needed except QuickChart."""
import json
import pandas as pd

GROUP_COLUMNS = ["none", "issue_priority", "issue_type", "issue_proj", "issue_assignee",
                 "issue_status", "issue_resolution", "month_created", "year_created"]

def load_data(path):
    df = pd.read_csv(path)
    df["created"] = pd.to_datetime(df["issue_created"], errors="coerce", utc=True)
    df["resolved"] = pd.to_datetime(df["issue_resolution_date"], errors="coerce", utc=True)
    days = (df["resolved"] - df["created"]).dt.total_seconds() / 86400
    df["resolution_days"] = days.where(days >= 0)   # negative or missing -> excluded from duration stats
    return df

def _r2(x):
    return None if x is None or pd.isna(x) else round(float(x), 2)

def query_tickets(df, priority=None, issue_type=None, project=None, assignee=None, status=None,
                  resolution=None, created_from=None, created_to=None, only_resolved=False,
                  group_by="none", top_n=20):
    if group_by not in GROUP_COLUMNS:
        return {"error": f"group_by must be one of {GROUP_COLUMNS}"}
    top_n = max(1, min(int(top_n or 20), 100))
    d = df
    applied = {}
    for col, val, name in [("issue_priority", priority, "priority"), ("issue_type", issue_type, "issue_type"),
                           ("issue_proj", project, "project"), ("issue_assignee", assignee, "assignee"),
                           ("issue_status", status, "status"), ("issue_resolution", resolution, "resolution")]:
        if val:
            d = d[d[col].astype(str).str.lower() == str(val).lower()]
            applied[name] = val
    try:
        if created_from:
            d = d[d["created"] >= pd.Timestamp(created_from, tz="UTC")]; applied["created_from"] = created_from
        if created_to:   # inclusive of the whole end day
            d = d[d["created"] < pd.Timestamp(created_to, tz="UTC") + pd.Timedelta(days=1)]; applied["created_to"] = created_to
    except Exception as e:
        return {"error": f"bad date, use YYYY-MM-DD ({e})"}
    if only_resolved:
        d = d[d["resolved"].notna()]; applied["only_resolved"] = True

    if group_by == "none":
        key = pd.Series("ALL", index=d.index)
    elif group_by == "month_created":
        key = d["created"].dt.strftime("%Y-%m").fillna("missing")
    elif group_by == "year_created":
        key = d["created"].dt.strftime("%Y").fillna("missing")
    else:
        key = d[group_by].fillna("missing").astype(str)

    g = d.assign(_k=key).groupby("_k")
    out = g.agg(count=("_k", "size"), resolved_with_duration=("resolution_days", "count"),
                avg_resolution_days=("resolution_days", "mean"),
                median_resolution_days=("resolution_days", "median")).reset_index()
    total = len(d)
    out["pct_of_total"] = (out["count"] / total * 100).round(2) if total else None
    series_like = group_by in ("month_created", "year_created")
    out = out.sort_values("_k" if series_like else "count", ascending=series_like)
    distinct = len(out)
    if not series_like:
        out = out.head(top_n)
    groups = [{"key": r["_k"], "count": int(r["count"]), "pct_of_total": _r2(r["pct_of_total"]),
               "resolved_with_duration": int(r["resolved_with_duration"]),
               "avg_resolution_days": _r2(r["avg_resolution_days"]),
               "median_resolution_days": _r2(r["median_resolution_days"])} for _, r in out.iterrows()]
    rd = d["resolution_days"].dropna()
    longest = d.nlargest(10, "resolution_days")[["id", "issue_proj", "issue_priority", "resolution_days"]]
    return {
        "filters_applied": applied or "none (whole dataset)",
        "group_by": group_by,
        "total_rows_matched": int(total),
        "distinct_groups": int(distinct),
        "groups": groups,
        "unresolved_rows_no_resolution_date": int(d["resolved"].isna().sum()),
        "resolution_overall": {"rows_with_valid_duration": int(len(rd)), "avg_days": _r2(rd.mean()) if len(rd) else None,
                               "median_days": _r2(rd.median()) if len(rd) else None,
                               "max_days": _r2(rd.max()) if len(rd) else None},
        "longest_10": [{"id": int(r["id"]), "project": r["issue_proj"], "priority": r["issue_priority"],
                        "days": _r2(r["resolution_days"])} for _, r in longest.iterrows()],
        "first_created": None if d["created"].dropna().empty else d["created"].min().isoformat(),
        "last_created": None if d["created"].dropna().empty else d["created"].max().isoformat(),
        "note": "Durations = issue_resolution_date - issue_created; rows without a valid resolution date are excluded from duration stats.",
    }

PALETTE = ["#2563eb", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316", "#64748b"]

def build_chart_config(chart_type, title, labels, values, series_name="Tickets", x_label=None, y_label=None):
    if len(labels) != len(values) or not labels:
        raise ValueError("labels and values must be non-empty and the same length")
    values = [float(v) for v in values]
    kind = {"horizontalBar": "bar"}.get(chart_type, chart_type)
    if kind not in ("bar", "line", "pie", "doughnut"):
        raise ValueError("chart_type must be bar, horizontalBar, line, pie or doughnut")
    ds = {"label": series_name, "data": values}
    if kind in ("pie", "doughnut"):
        ds["backgroundColor"] = [PALETTE[i % len(PALETTE)] for i in range(len(values))]
    elif kind == "line":
        ds.update(borderColor=PALETTE[0], backgroundColor=PALETTE[0], fill=False, tension=0.2, pointRadius=2)
    else:
        ds["backgroundColor"] = PALETTE[0]
    opts = {"plugins": {"title": {"display": True, "text": title},
                        "legend": {"display": kind in ("pie", "doughnut")}}}
    if kind in ("bar", "line"):
        opts["scales"] = {"x": {"title": {"display": bool(x_label), "text": x_label or ""}},
                          "y": {"title": {"display": bool(y_label), "text": y_label or ""}, "beginAtZero": True}}
    if chart_type == "horizontalBar":
        opts["indexAxis"] = "y"
    return {"type": kind, "data": {"labels": [str(l) for l in labels], "datasets": [ds]}, "options": opts}

def create_chart(chart_type, title, labels, values, series_name="Tickets", x_label=None, y_label=None,
                 width=700, height=420, post=None):
    cfg = build_chart_config(chart_type, title, labels, values, series_name, x_label, y_label)
    body = {"chart": cfg, "width": width, "height": height, "backgroundColor": "white", "version": "4", "format": "png"}
    if post is None:
        import requests
        post = lambda url, payload: requests.post(url, json=payload, timeout=60)
    r = post("https://quickchart.io/chart/create", body)
    if r.status_code >= 300:
        return {"error": f"QuickChart error {r.status_code}: {r.text[:200]}"}
    url = r.json().get("url")
    return {"chart_url": url, "markdown": f"![{title}]({url})",
            "note": "Free QuickChart links expire after 3 days."}
