# Help Desk Ticket Analysis: AI Data Analyst Agent

Chat with a 66,691-ticket help desk dataset in plain English. Claude, orchestrated by n8n, reads the data from NocoDB, computes statistics, writes reports and draws charts through QuickChart. Conversation memory keeps follow-up questions in context.

**Stack:** NocoDB, n8n, Claude (Anthropic API), QuickChart, Window Buffer Memory, n8n chat interface. Earlier phases: Python (Pandas) exploratory analysis and a Power BI dashboard. No SQL is used.

## Streamlit dashboard

**[Open the deployed Help Desk Ticket Analysis app](https://app-desk-ticket-analysis-ai-agent-6s3qzjksnc8ckq7gw94qce.streamlit.app/)**

The repository root `app.py` is the Streamlit Cloud entry point and launches `direct_agent/app.py`. In the app, upload the cleaned `cleaned_issues.csv` dataset in the sidebar. The dataset is intentionally not committed to this public repository. The dashboard charts work without an AI key; Gemini or Claude chat requires the corresponding API key in the sidebar or deployment secrets.

## Dataset
`issues.csv`: 66,691 tickets, 58 columns, 358 projects, 15 Apr 2007 to 14 Mar 2023. Resolved (valid duration): 28,496; average resolution 79.28 days, median 11.10, maximum 3,831.97. Data is not stored in this repo. Column notes: [docs/COLUMN_SCHEMA.md](docs/COLUMN_SCHEMA.md).

## Repository layout
| Path | What |
|---|---|
| `workflows/1_main_help_desk_agent.json` | Chat trigger, Claude agent, memory, two tools |
| `workflows/2_query_help_desk_data.json` | Pages through all NocoDB rows and aggregates them |
| `workflows/3_create_visual_chart.json` | Claude builds a Chart.js config, QuickChart renders it |
| `workflows/code/aggregate.js` | Aggregation logic (tested locally on the full CSV) |
| `prompts/` | System prompts and chart output schema |
| `docs/ARCHITECTURE.md`, `docs/SETUP_GUIDE.md`, `docs/TEST_PLAN.md` | Design, beginner setup, tests |
| `python/` | Original verification script and `upload_to_nocodb.py` (API upload, dry-run tested only) |
| `tools/build_workflows.py` | Regenerates the workflow JSON files |

## Two ways to run the agent
1. `workflows/` + NocoDB + n8n (original architecture).
2. `direct_agent/`: terminal chat that reads the CSV directly. No NocoDB or n8n, easiest to get running. Works with Google Gemini (free key from AI Studio) or Anthropic Claude, in the terminal or as a Streamlit web page (`direct_agent/app.py`). See `direct_agent/README.md`.

## Project status (honest)
- Done and verified: aggregation logic (both the n8n code and the pandas tools in `direct_agent/`) matches the Pandas/Power BI numbers on all rows. `direct_agent/` has 14 offline tests (`tests/test_direct_agent.py`) that pass on the real `cleaned_issues.csv`. Its output also matched `aggregate.js` for all 9 `group_by` options on a synthetic CSV built to the documented statistics. `tests/test_gemini_agent.py` checks the Gemini wiring against a fake local server. The Streamlit page was exercised headless with fake models. The live Gemini and Claude chats have not yet been run with a real API key.
- Written but **not yet run on a live n8n + NocoDB + Anthropic setup**: the three workflow JSON files. Follow [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md), then record results in [docs/TEST_PLAN.md](docs/TEST_PLAN.md). The live tests there are all PENDING.

## Power BI dashboard
Add your exported dashboard screenshots to `docs/images/` and link them here, for example `![Dashboard](docs/images/dashboard.png)`. The `.pbix` file is git-ignored; attach it to a GitHub Release if you want to share it.

## Security
No keys are stored in this repo. Put the NocoDB token and Anthropic key only in n8n Credentials. `.gitignore` excludes CSV, `.env` and `.pbix`.
