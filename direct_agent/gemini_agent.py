"""Terminal chat with the help desk dataset using Google Gemini (works with a free AI Studio key).

Same pandas tools and system prompt as agent.py (Claude version); only the model changes.

Usage:
    $env:GEMINI_API_KEY="..."               # macOS/Linux: export GEMINI_API_KEY=...
    python direct_agent/gemini_agent.py path/to/cleaned_issues.csv

Optional: GEMINI_MODEL overrides the model (default: gemini-flash-latest, an alias for the newest Flash).
"""
import os
import sys

import agent
import tools

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
MAX_TOOL_CALLS = 8  # safety stop for runaway tool loops, per question


def make_tools(df):
    """Python functions the Gemini SDK calls automatically. Names match the shared system prompt."""

    def query_tickets(group_by: str = "none", top_n: int = 20, priority: str = "",
                      issue_type: str = "", project: str = "", assignee: str = "",
                      status: str = "", created_from: str = "", created_to: str = "") -> dict:
        """Aggregate the whole help desk ticket table (optionally filtered) and return summary
        numbers: counts, percentages, resolution-time stats per group, the 10 slowest tickets and
        the date range. Never returns raw rows. Always call this before answering a data question.

        Args:
            group_by: One of none, issue_priority, issue_type, issue_proj, issue_assignee,
                issue_status, issue_resolution, month_created, year_created. Use none for totals.
            top_n: Number of groups to return (default 20, max 100). Ignored for month_created and year_created.
            priority: Optional filter on issue_priority, case-insensitive (e.g. High, unknown).
            issue_type: Optional filter on issue_type, case-insensitive.
            project: Optional filter on issue_proj, case-insensitive.
            assignee: Optional filter on issue_assignee, case-insensitive (Unassigned is a real value).
            status: Optional filter on issue_status, case-insensitive.
            created_from: Optional start date, YYYY-MM-DD, on or after issue_created.
            created_to: Optional end date, YYYY-MM-DD, on or before issue_created (whole day included).
        """
        args = {"group_by": group_by, "top_n": top_n, "priority": priority,
                "issue_type": issue_type, "project": project, "assignee": assignee,
                "status": status, "created_from": created_from, "created_to": created_to}
        return tools.run_tool(df, "query_tickets", {k: v for k, v in args.items() if v != ""})

    def create_chart(chart_type: str, title: str, labels: list[str], values: list[float],
                     x_label: str = "", y_label: str = "") -> dict:
        """Draw a chart image from labels and values already returned by query_tickets. Use only
        those exact numbers. Returns a Markdown image that must be shown to the user as given.

        Args:
            chart_type: One of bar, horizontalBar, pie. Never use line or doughnut charts.
            title: Chart title.
            labels: Category or time labels.
            values: One number per label.
            x_label: Optional x-axis title.
            y_label: Optional y-axis title.
        """
        args = {"chart_type": chart_type, "title": title, "labels": labels, "values": values}
        if x_label:
            args["x_label"] = x_label
        if y_label:
            args["y_label"] = y_label
        return tools.run_tool(df, "create_chart", args)

    return [query_tickets, create_chart]


def new_chat(client, df, model=None):
    """Start a chat session. The chat object keeps the conversation history (memory)."""
    from google.genai import types
    config = types.GenerateContentConfig(
        system_instruction=agent.build_system_prompt(),
        tools=make_tools(df),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=MAX_TOOL_CALLS),
    )
    return client.chats.create(model=model or MODEL, config=config)


def ask(chat, text):
    """Send one question; the SDK runs the tool calls and returns Gemini's final answer."""
    resp = chat.send_message(text)
    return (resp.text or "").strip() or "(no answer returned)"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    csv_path = argv[0] if argv else os.environ.get("HELPDESK_CSV", "cleaned_issues.csv")
    if not os.path.exists(csv_path):
        print(f"CSV not found: {csv_path}\nUsage: python direct_agent/gemini_agent.py path/to/cleaned_issues.csv")
        return 2
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print("Set the GEMINI_API_KEY environment variable first (see direct_agent/README.md).")
        return 2
    from google import genai
    client = genai.Client(api_key=api_key)
    df = tools.load_data(csv_path)
    chat = new_chat(client, df)
    print(f"Loaded {len(df):,} tickets. Model: {MODEL}. Ask a question, or type 'exit' to quit, 'reset' to clear memory.")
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
            chat = new_chat(client, df)
            print("Memory cleared.")
            continue
        try:
            print("\nAgent:", ask(chat, q))
        except Exception as e:  # noqa: BLE001 - keep the chat alive on API/network errors
            msg = str(e)
            print(f"\nError: {msg[:500]}")
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                print("Free-tier limit reached. Wait a minute and ask again, or set GEMINI_MODEL to another model.")


if __name__ == "__main__":
    sys.exit(main())
