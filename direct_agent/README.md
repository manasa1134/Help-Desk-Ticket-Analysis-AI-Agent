# Direct agent (terminal chat, no NocoDB or n8n)

Chat with the help desk dataset from your terminal. Claude calls two Python tools:

- `query_tickets` filters, groups and aggregates the whole CSV with pandas (same logic and output fields as `workflows/code/aggregate.js`).
- `create_chart` builds a Chart.js config from the numbers Claude just retrieved and renders it through QuickChart, returning a Markdown image link.

It reuses `prompts/main_agent_system_prompt.md`, so answers follow the same rules as the n8n version. Conversation memory keeps the last 10 question/answer pairs.

## Run it
1. Python 3.9+ and your `cleaned_issues.csv` (not stored in this repo).
2. Install: `pip install -r direct_agent/requirements.txt`
3. Set your Anthropic API key in the terminal (never in a file that is committed):
   - macOS / Linux: `export ANTHROPIC_API_KEY=your-key`
   - Windows PowerShell: `$env:ANTHROPIC_API_KEY="your-key"`
4. Start: `python direct_agent/agent.py path/to/cleaned_issues.csv`

Optional: `ANTHROPIC_MODEL` overrides the model (default `claude-sonnet-5-5`). Type `reset` to clear memory, `exit` to quit.

## Try these
- How many total tickets are available?
- Which priority has the highest number of tickets?
- Generate a report on High priority tickets.
- Create a bar chart showing ticket distribution by priority.
- Create a line chart showing monthly ticket trends.
- Generate a report for 2016-01-01 to 2016-12-31.

Charts are drawn by the public QuickChart service, so chart requests need internet access. Chart images are served from quickchart.io links.

## Tests (offline, no API key needed)
`python tests/test_direct_agent.py path/to/cleaned_issues.csv`

Checks the tools against the known dataset numbers (66,691 rows, avg 79.28 / median 11.10 / max 3,831.97 days, priority counts) and the chat loop with a fake Claude client.
