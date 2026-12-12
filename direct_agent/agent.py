"""Terminal chat agent: Claude + pandas tools over the Help Desk CSV (no NocoDB/n8n).

  pip install -r requirements.txt
  PowerShell:  $env:ANTHROPIC_API_KEY="your-key"
  python agent.py --csv cleaned_issues.csv
Type 'exit' to quit.
"""
import argparse, json, os, sys
from tools import load_data, query_tickets, create_chart, GROUP_COLUMNS

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
MEMORY_TURNS = 10      # window buffer memory: last 10 question/answer pairs
MAX_TOOL_ROUNDS = 12

SYSTEM_PROMPT = open(os.path.join(os.path.dirname(__file__), "system_prompt.md"), encoding="utf-8").read()

TOOLS = [
    {"name": "query_tickets",
     "description": "Filters the WHOLE ticket dataset (66,691 rows), groups it, and returns counts, percentages and resolution-time statistics. Use for every data question. Never guess numbers.",
     "input_schema": {"type": "object", "properties": {
         "priority": {"type": "string", "description": "e.g. High, Medium, Highest, Blocker, Low, Lowest, unknown"},
         "issue_type": {"type": "string"}, "project": {"type": "string"}, "assignee": {"type": "string"},
         "status": {"type": "string"}, "resolution": {"type": "string"},
         "created_from": {"type": "string", "description": "YYYY-MM-DD, inclusive"},
         "created_to": {"type": "string", "description": "YYYY-MM-DD, inclusive"},
         "only_resolved": {"type": "boolean"},
         "group_by": {"type": "string", "enum": GROUP_COLUMNS},
         "top_n": {"type": "integer", "description": "groups to return, default 20, max 100"}}}},
    {"name": "create_chart",
     "description": "Draws a chart image through QuickChart. Pass labels and values copied exactly from query_tickets output.",
     "input_schema": {"type": "object", "required": ["chart_type", "title", "labels", "values"], "properties": {
         "chart_type": {"type": "string", "enum": ["bar", "horizontalBar", "line", "pie", "doughnut"]},
         "title": {"type": "string"}, "labels": {"type": "array", "items": {"type": "string"}},
         "values": {"type": "array", "items": {"type": "number"}},
         "series_name": {"type": "string"}, "x_label": {"type": "string"}, "y_label": {"type": "string"}}}},
]

def run_tool(df, name, args):
    try:
        if name == "query_tickets":
            return query_tickets(df, **args)
        if name == "create_chart":
            return create_chart(**args)
        return {"error": f"unknown tool {name}"}
    except Exception as e:   # tell the model, never crash the chat
        return {"error": f"{type(e).__name__}: {e}"}

def answer(client, df, history, question, model=MODEL):
    """One user turn. `history` holds only final text of past turns (keeps tool_use/tool_result pairs valid)."""
    messages = history[-2 * MEMORY_TURNS:] + [{"role": "user", "content": question}]
    for _ in range(MAX_TOOL_ROUNDS):
        resp = client.messages.create(model=model, max_tokens=4096, system=SYSTEM_PROMPT, tools=TOOLS, messages=messages)
        if resp.stop_reason != "tool_use":
            text = "".join(b.text for b in resp.content if b.type == "text")
            history += [{"role": "user", "content": question}, {"role": "assistant", "content": text}]
            return text
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                out = run_tool(df, b.name, b.input)
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": json.dumps(out, default=str)})
        messages.append({"role": "user", "content": results})
    return "Stopped: too many tool steps. Please ask a narrower question."

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="cleaned_issues.csv")
    a = ap.parse_args()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY first (see top of this file).")
    import anthropic
    client = anthropic.Anthropic()
    df = load_data(a.csv)
    print(f"Loaded {len(df):,} tickets. Ask a question (type 'exit' to quit).\n")
    history = []
    while True:
        q = input("You: ").strip()
        if q.lower() in ("exit", "quit"):
            break
        if q:
            print("\nAnalyst:", answer(client, df, history, q), "\n")

if __name__ == "__main__":
    main()
