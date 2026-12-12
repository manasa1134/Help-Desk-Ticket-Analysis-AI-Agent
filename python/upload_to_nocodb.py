"""
Upload cleaned_issues.csv into NocoDB through its REST API (no browser upload needed).

Run on YOUR computer (your token never leaves your machine).

  pip install pandas requests
  Windows PowerShell:  $env:NOCODB_TOKEN="paste-token-here"
  Mac/Linux:           export NOCODB_TOKEN="paste-token-here"

  1) Test without touching NocoDB:
     python upload_to_nocodb.py --csv cleaned_issues.csv --dry-run
  2) Real run (creates table 'issues' in your base and uploads all rows):
     python upload_to_nocodb.py --csv cleaned_issues.csv --base-id YOUR_BASE_ID
  3) If it stops midway, resume into the SAME table:
     python upload_to_nocodb.py --csv cleaned_issues.csv --table-id TABLE_ID --start-row 20000

Notes
- Column `id` is uploaded as `ticket_id` because NocoDB already adds its own primary key called `Id`
  and the two names would collide. Everything else keeps its original name.
- Endpoints used (NocoDB v2): POST /api/v2/meta/bases/{baseId}/tables  and  POST /api/v2/tables/{tableId}/records
"""
import argparse, json, math, os, sys, time
import pandas as pd

DATE_COLS = ["issue_created", "issue_resolution_date", "last_change_date", "started", "ended"]

def infer_columns(df, dates_as_text):
    cols = []
    for c in df.columns:
        s = df[c]
        if c in DATE_COLS and not dates_as_text:
            uidt = "DateTime"
        elif pd.api.types.is_integer_dtype(s):
            uidt = "Number"
        elif pd.api.types.is_float_dtype(s):
            nn = s.dropna()
            uidt = "Number" if len(nn) and (nn == nn.round()).all() else "Decimal"
        else:
            uidt = "SingleLineText"
        cols.append({"title": c, "uidt": uidt})
    return cols

def clean_value(v, uidt):
    if v is None or (isinstance(v, float) and math.isnan(v)) or (v is pd.NaT):
        return None
    if uidt == "Number":
        return int(v)
    if uidt == "Decimal":
        return float(v)
    return str(v)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--base-url", default="https://app.nocodb.com")
    ap.add_argument("--base-id", help="Base (project) id, starts with p. Needed to create the table.")
    ap.add_argument("--table-id", help="Existing table id: skip creation and only insert rows.")
    ap.add_argument("--table-title", default="issues")
    ap.add_argument("--batch", type=int, default=500)
    ap.add_argument("--start-row", type=int, default=0)
    ap.add_argument("--dates-as-text", action="store_true", help="Store date columns as text instead of DateTime.")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    df = pd.read_csv(a.csv).rename(columns={"id": "ticket_id"})
    print(f"Read {len(df):,} rows x {df.shape[1]} columns")
    cols = infer_columns(df, a.dates_as_text)
    types = {c["title"]: c["uidt"] for c in cols}
    print("Column types:", {t: sum(1 for c in cols if c['uidt'] == t) for t in sorted(set(types.values()))})

    if a.dry_run:
        first = [{k: clean_value(v, types[k]) for k, v in r.items()} for r in df.head(a.batch).to_dict("records")]
        json.dumps(first)  # raises if anything is not JSON-serialisable
        nb = math.ceil((len(df) - a.start_row) / a.batch)
        print(f"DRY RUN OK: would create table '{a.table_title}' with {len(cols)} columns and send {nb} batches of up to {a.batch} rows.")
        print("Sample row:", json.dumps(first[0])[:300], "...")
        return

    import requests
    token = os.environ.get("NOCODB_TOKEN")
    if not token:
        sys.exit("Set the NOCODB_TOKEN environment variable first (see top of this file).")
    H = {"xc-token": token, "Content-Type": "application/json", "Accept": "application/json"}

    table_id = a.table_id
    if not table_id:
        if not a.base_id:
            sys.exit("Give --base-id (to create the table) or --table-id (to use an existing one).")
        r = requests.post(f"{a.base_url}/api/v2/meta/bases/{a.base_id}/tables", headers=H,
                          json={"title": a.table_title, "table_name": a.table_title, "columns": cols}, timeout=120)
        if r.status_code >= 300:
            sys.exit(f"Table creation failed ({r.status_code}): {r.text[:500]}")
        table_id = r.json()["id"]
        print("Created table. TABLE ID =", table_id, " (save this; needed for n8n and for resuming)")

    url = f"{a.base_url}/api/v2/tables/{table_id}/records"
    total = len(df)
    for start in range(a.start_row, total, a.batch):
        chunk = df.iloc[start:start + a.batch]
        payload = [{k: clean_value(v, types[k]) for k, v in r.items()} for r in chunk.to_dict("records")]
        for attempt in range(4):
            r = requests.post(url, headers=H, json=payload, timeout=300)
            if r.status_code < 300:
                break
            print(f"  batch at row {start} failed ({r.status_code}) attempt {attempt+1}: {r.text[:300]}")
            time.sleep(3 * (attempt + 1))
        else:
            sys.exit(f"Stopped at row {start}. Fix the error, then resume with --table-id {table_id} --start-row {start}")
        print(f"Uploaded rows {start:,} to {start + len(chunk):,} of {total:,}")
    print("DONE. In NocoDB the table should now show", f"{total:,}", "records (plus none if you started from empty).")

if __name__ == "__main__":
    main()
