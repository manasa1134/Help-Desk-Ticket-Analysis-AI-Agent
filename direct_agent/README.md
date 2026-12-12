# Direct-CSV version (no NocoDB / n8n)

A terminal chat agent: Claude (Anthropic API) calls two tools, `query_tickets` (pandas over all 66,691 rows) and `create_chart` (QuickChart), and remembers the last 10 question/answer pairs (window-buffer-style memory).

This is a **simplified alternative** to the NocoDB + n8n architecture in the main README. Same analyst prompt, same numbers, fewer moving parts.

## Run (Windows PowerShell, in this folder, with cleaned_issues.csv here or pass its path)
```
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY="your-key"       # create at https://console.anthropic.com (pay-per-use)
python agent.py --csv cleaned_issues.csv
```
Charts print as a URL: open it in your browser (free QuickChart links expire after 3 days).

## What is tested
`python tests/test_direct_agent.py cleaned_issues.csv` (from the repo root) checks the tools against the real data (totals, priority counts, resolution stats, date filters, chart config) and the agent loop/memory with a fake Claude client. **Not tested here:** real Claude API calls and the live QuickChart request. First real run on your machine is the actual test.
