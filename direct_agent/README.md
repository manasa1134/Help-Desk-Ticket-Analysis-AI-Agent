# Direct agent (terminal chat, no NocoDB or n8n)

Chat with the help desk dataset from your terminal. The model calls two Python tools:

- `query_tickets` filters, groups and aggregates the whole CSV with pandas (same logic and output fields as `workflows/code/aggregate.js`).
- `create_chart` builds a Chart.js config from the numbers the model just retrieved and renders it through QuickChart, returning a Markdown image link.

It reuses `prompts/main_agent_system_prompt.md`, so answers follow the same rules as the n8n version. Two interchangeable front ends share the same tools:

| File | Model provider | Key variable | Cost |
|---|---|---|---|
| `gemini_agent.py` | Google Gemini | `GEMINI_API_KEY` | Free tier available from Google AI Studio (rate limits apply) |
| `agent.py` | Anthropic Claude | `ANTHROPIC_API_KEY` | Paid API usage |

## Browser chat (Streamlit)
`app.py` is a web page version of the same agent: chat box, example questions, charts shown inline, and summary numbers at the top.

1. `pip install -r direct_agent/requirements.txt`
2. From the repo folder: `python -m streamlit run direct_agent/app.py` (the first run may ask for an email in the terminal; just press Enter).
3. Your browser opens at http://localhost:8501. In the sidebar choose **Gemini (free key)** or **Claude**, paste your API key, and load `cleaned_issues.csv` by upload or by typing its path (a path copied with "Copy as path" works, quotes included).
4. Ask a question in the chat box, or click one of the example questions.

The key you paste lives only in that browser session's memory and is never saved to a file. You can also set `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` / `HELPDESK_CSV` before starting so the sidebar is pre-filled. Stop the app with Ctrl+C in the terminal.

## Run it in the terminal with Gemini (free key)
1. Python 3.9+ and your `cleaned_issues.csv` (not stored in this repo).
2. Install: `pip install -r direct_agent/requirements.txt`
3. Create a key at https://aistudio.google.com/apikey, then set it in the terminal (never in a file that is committed):
   - Windows PowerShell: `$env:GEMINI_API_KEY="your-key"`
   - macOS / Linux: `export GEMINI_API_KEY=your-key`
4. Start: `python direct_agent/gemini_agent.py path/to/cleaned_issues.csv`

`GEMINI_MODEL` overrides the model (default `gemini-flash-latest`, an alias for the newest Flash model). If you hit a rate limit or the model is not available for your key, pick another model shown in AI Studio and set it, for example `$env:GEMINI_MODEL="model-name"`.

## Run it with Claude
Same steps, but set `ANTHROPIC_API_KEY` and start `python direct_agent/agent.py path/to/cleaned_issues.csv`. `ANTHROPIC_MODEL` overrides the model (default `claude-sonnet-5-5`).

In either chat, type `reset` to clear memory and `exit` to quit. Gemini keeps the whole conversation; the Claude version keeps the last 10 question/answer pairs.

## Try these
- How many total tickets are available?
- Which priority has the highest number of tickets?
- Generate a report on High priority tickets.
- Create a bar chart showing ticket distribution by priority.
- Create a line chart showing monthly ticket trends.
- Generate a report for 2016-01-01 to 2016-12-31.

Charts are drawn by the public QuickChart service, so chart requests need internet access. Chart images are served from quickchart.io links.

## Tests (offline, no API key needed)
- `python tests/test_direct_agent.py path/to/cleaned_issues.csv` checks the tools against the known dataset numbers (66,691 rows, avg 79.28 / median 11.10 / max 3,831.97 days, priority counts) and the Claude chat loop with a fake client.
- `python tests/test_gemini_agent.py path/to/cleaned_issues.csv` runs the real Gemini SDK against a fake Gemini server on your own computer, to check tool schemas, tool execution on your CSV and conversation memory.

These tests do not prove how good a model's answers are. The first real question to a model is the live check.
