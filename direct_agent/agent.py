"""Terminal chat with the help desk dataset (Claude + pandas tools, no NocoDB / n8n).

Usage:
    export ANTHROPIC_API_KEY=...            # Windows PowerShell: $env:ANTHROPIC_API_KEY="..."
    python direct_agent/agent.py path/to/cleaned_issues.csv
"""
import json
import os
import sys

import tools

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
MAX_TOOL_ROUNDS = 8        # safety stop for runaway tool loops
MAX_HISTORY_MESSAGES = 20  # conversation memory: last 10 question/answer pairs
PROMPT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "prompts", "main_agent_system_prompt.md")

_FALLBACK_PROMPT = (
    "You are a professional AI-powered Help Desk Data Analyst. Always retrieve actual data with "
    "your tools before answering. Never invent numbers. Say plainly when a tool returns an error "
    "or zero rows."
)
_DIRECT_NOTES = """
---
TOOL USAGE NOTES (direct agent):

You have two tools.

1. "query_tickets": aggregates the WHOLE ticket table (optionally filtered) and returns summary numbers. It never returns raw rows. Inputs: group_by (none, issue_priority, issue_type, issue_proj, issue_assignee, issue_status, issue_resolution, month_created, year_created), top_n (default 20, max 100), and optional filters priority, issue_type, project, assignee, status, created_from, created_to (YYYY-MM-DD).
2. "create_chart": pass chart_type, title, and the exact labels and values you got from query_tickets. It returns a Markdown image; show it to the user as given.
"""


def build_system_prompt(path=PROMPT_PATH):
    """Reuse the n8n system prompt and its column facts; swap in the direct agent's tool notes."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return _FALLBACK_PROMPT + _DIRECT_NOTES
    head = text.split("\n---\nTOOL USAGE NOTES")[0]
    head = head.replace("using actual records retrieved from NocoDB",
                        "using actual numbers computed from the ticket dataset")
    facts = ""
    if "Column facts you must respect:" in text:
        facts = "\nColumn facts you must respect:" + text.split("Column facts you must respect:", 1)[1]
    return head.rstrip() + "\n" + _DIRECT_NOTES + facts


def _text_of(content):
    return "".join(b.text for b in content if getattr(b, "type", None) == "text").strip()


def answer(client, df, history, user_text, model=None, system=None):
    """Run one user turn: let Claude call tools until it answers, then remember the exchange.

    `history` holds plain user/assistant text from earlier turns (it is updated in place).
    Tool calls made within a turn are not kept across turns; the final answer carries the numbers.
    """
    system = system or build_system_prompt()
    user_msg = {"role": "user", "content": user_text}
    messages = list(history) + [user_msg]
    final = None
    for _ in range(MAX_TOOL_ROUNDS):
        resp = client.messages.create(model=model or MODEL, max_tokens=4096, system=system,
                                      tools=tools.TOOL_SCHEMAS, messages=messages)
        if resp.stop_reason != "tool_use":
            final = _text_of(resp.content) or "(no answer returned)"
            break
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if getattr(block, "type", None) == "tool_use":
                out = tools.run_tool(df, block.name, block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": json.dumps(out)})
        messages.append({"role": "user", "content": results})
    if final is None:
        final = "I stopped because the analysis needed too many tool calls. Please ask a narrower question."
    history.extend([user_msg, {"role": "assistant", "content": final}])
    del history[:-MAX_HISTORY_MESSAGES]
    return final


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    csv_path = argv[0] if argv else os.environ.get("HELPDESK_CSV", "cleaned_issues.csv")
    if not os.path.exists(csv_path):
        print(f"CSV not found: {csv_path}\nUsage: python direct_agent/agent.py path/to/cleaned_issues.csv")
        return 2
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set the ANTHROPIC_API_KEY environment variable first (see direct_agent/README.md).")
        return 2
    import anthropic
    client = anthropic.Anthropic()
    df = tools.load_data(csv_path)
    print(f"Loaded {len(df):,} tickets. Ask a question, or type 'exit' to quit, 'reset' to clear memory.")
    history = []
    while True:
        try:
            q = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not q:
            continue
        if q.lower() in ("exit", "quit"):
            return 0
        if q.lower() == "reset":
            history.clear()
            print("Memory cleared.")
            continue
        try:
            print("\nAgent:", answer(client, df, history, q))
        except Exception as e:  # noqa: BLE001 - keep the chat alive on API/network errors
            print(f"\nError: {e}")


if __name__ == "__main__":
    sys.exit(main())
