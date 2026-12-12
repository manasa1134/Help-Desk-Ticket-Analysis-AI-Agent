# Setup guide (beginner, step by step)

Do the steps in order. Finish each "Check" before moving on. Prices and free-tier limits change, so confirm them on each vendor's pricing page before you add a card.

## Step 1. NocoDB: create the database
1. Go to https://app.nocodb.com and sign up (free plan exists; check https://nocodb.com/pricing for current limits). If the CSV import is refused because of size or row limits, self-host NocoDB with Docker instead: https://nocodb.com/docs/self-hosting
2. Create a base named **Help Desk Ticket Analysis**.
3. In the base choose **Import Data -> CSV** (menu wording may vary slightly) and upload `issues.csv` (use the same file as your Python/Power BI work).
4. Name the table **issues**.
5. Open the table. Bottom-left shows the record count.
   **Check:** it must say **66,691**.
6. Open the field list. **Check:** 58 fields. Compare names with `docs/COLUMN_SCHEMA.md`. Note the type NocoDB gave `issue_created` and `issue_resolution_date` (DateTime is best; text also works for the aggregation code).
7. Create an API token: click your account/team menu -> **Account Settings (or Team & Settings) -> Tokens -> Add new token**. Copy it once and store it in a password manager. Never paste it in GitHub, chat, or screenshots.
8. Find your **table ID** (starts with `m`): open the table, click the table's "..." menu -> *Copy Table ID* / *API snippets* (or read it from the URL). Also note your base URL (`https://app.nocodb.com` for cloud).
9. Test the API from a terminal (replace the two placeholders):
   `curl -H "xc-token: YOUR_TOKEN" "https://app.nocodb.com/api/v2/tables/YOUR_TABLE_ID/records?limit=2"`
   **Check:** JSON with a `list` array and a `pageInfo` object (look for `totalRows` = 66691 and `isLastPage`). If `pageInfo` is named differently, tell me the exact response and I will adjust the pagination expression in Workflow 2.

### Step 1 alternative: upload with the Python script (use this if the browser upload fails)
1. In NocoDB create the API token (step 7 above). Find your base id in the browser address bar: `app.nocodb.com/<workspace>/<baseId>/...` (starts with `p`).
2. On your computer: `pip install pandas requests`
3. Set the token for this terminal only (PowerShell): `$env:NOCODB_TOKEN="your-token"`
4. Test: `python python/upload_to_nocodb.py --csv cleaned_issues.csv --dry-run`
5. Real run: `python python/upload_to_nocodb.py --csv cleaned_issues.csv --base-id YOUR_BASE_ID`
   It prints the **TABLE ID**: copy it. The column `id` is stored as `ticket_id`. If it stops, rerun with `--table-id ... --start-row N` as printed.
6. Delete any empty table you created earlier by hand, then do the checks (66,691 records, 59 fields = 58 + NocoDB's own `Id`).

## Step 2. n8n
1. Use n8n Cloud (https://n8n.io, has a free trial) or self-host (https://docs.n8n.io/hosting/). Note: the Window Buffer Memory (Simple Memory) node does not work in queue mode (n8n docs).
2. Create credentials (Credentials -> Add):
   - **Header Auth**: name `NocoDB xc-token`, Header Name `xc-token`, Value = your NocoDB token.
   - **Anthropic**: name `Anthropic account`, API key from https://console.anthropic.com (API usage is billed per token; the Claude.ai subscription does not include API credit).
3. QuickChart needs no account for the free tier (https://quickchart.io/documentation/). Free-tier short URLs expire after 3 days, so save charts you need to keep.

## Step 3. Import the workflows (in this order)
Files are in `workflows/`. n8n: **Workflows -> Create workflow -> menu (...) -> Import from file**.
1. `2_query_help_desk_data.json`. Open node **Config** and set `baseUrl` and `tableId`. Open **Fetch All Pages From NocoDB** and select the `NocoDB xc-token` credential. Save.
   Test: click **Execute workflow** after pinning test input on **Tool Input** (`where` empty, `group_by` = `issue_priority`, `top_n` = 20).
   **Expected:** `total_rows_matched` 66691 and 7 priority groups (unknown 33,965, Medium 24,788, High 4,554, Highest 2,084, Blocker 656, Low 560, Lowest 84).
2. `3_create_visual_chart.json`. Select the Anthropic credential on **Claude Chart Model**. Save.
   Test with `chart_request` = `Bar chart titled "Example", labels A,B,C values 1,2,3`.
   **Expected:** `markdown` field containing a quickchart.io/chart/render/... link that opens a bar chart.
3. `1_main_help_desk_agent.json`. Select the Anthropic credential on **Claude Chat Model**. In both tool nodes (**Query Help Desk Data**, **Create Visual Chart**) pick the matching workflows from the dropdown. Save.
4. Open the main workflow and click **Open chat** (bottom of canvas) to talk to the agent.

If an imported node shows a version warning or a parameter looks empty, your n8n is newer than the template: re-create that one node from the node panel with the same settings from `tools/build_workflows.py`. These files are starter templates, not yet run on a live n8n instance (see `docs/TEST_PLAN.md` for status).

## Step 4. Memory and sessions
`Window Buffer Memory` uses `{{ $('When chat message received').item.json.sessionId }}` as its key, so every browser chat session gets its own history and users are not mixed. Context window length is 10 messages.

## Step 5. Making the chat reachable
In the Chat Trigger node you can enable "Make Chat Publicly Available" and activate the workflow to get a chat URL. Only do that if you accept that anyone with the link can spend your Anthropic credit; otherwise keep using **Open chat** inside n8n.

## Step 6. Export and keep safe
Workflows -> (...) -> Download. Exports do not contain credential values, but check before committing: search the file for your token text. `.gitignore` already blocks `.env`, CSV and PBIX files.
