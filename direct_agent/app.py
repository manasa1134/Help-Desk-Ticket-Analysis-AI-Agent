"""Streamlit chat UI for the help desk dataset (browser version of the terminal agents).

Run:  python -m streamlit run direct_agent/app.py

Pick Gemini (free AI Studio key) or Claude in the sidebar, load cleaned_issues.csv by upload or path,
paste your API key (or set GEMINI_API_KEY / ANTHROPIC_API_KEY first), then ask questions.
The key is kept only in this browser session's memory; it is never written to a file.
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agent
import gemini_agent
import tools

st.set_page_config(page_title="Help Desk Ticket Analysis", page_icon="🎫", layout="wide")

GEMINI, CLAUDE = "Gemini (free key)", "Claude"
EXAMPLES = [
    "How many total tickets are available?",
    "Which priority has the highest number of tickets?",
    "Create a bar chart showing ticket distribution by priority.",
    "Create a line chart showing monthly ticket trends.",
    "Generate a report on High priority tickets.",
    "What is the average resolution time?",
]


def env_key(provider):
    if provider == GEMINI:
        return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    return os.environ.get("ANTHROPIC_API_KEY") or ""


def load_dataset(uploaded, path):
    """Return (df, source_label), loading only when the source changed."""
    if uploaded is not None:
        sig = ("upload", uploaded.name, uploaded.size)
        if st.session_state.get("df_sig") != sig:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
                f.write(uploaded.getvalue())
            try:
                st.session_state.df = tools.load_data(f.name)
            finally:
                os.unlink(f.name)
            st.session_state.df_sig = sig
        return st.session_state.df, uploaded.name
    path = path.strip().strip('"').strip("'")
    if not path:
        return None, None
    if not os.path.exists(path):
        st.sidebar.error(f"File not found: {path}")
        return None, None
    sig = ("path", path, os.path.getmtime(path))
    if st.session_state.get("df_sig") != sig:
        st.session_state.df = tools.load_data(path)
        st.session_state.df_sig = sig
    return st.session_state.df, os.path.basename(path)


def make_responder(provider, key, model, df):
    """Build a function question -> answer text, with its own conversation memory."""
    if provider == GEMINI:
        from google import genai
        chat = gemini_agent.new_chat(genai.Client(api_key=key), df, model=model)
        return lambda q: gemini_agent.ask(chat, q)
    import anthropic
    client, history = anthropic.Anthropic(api_key=key), []
    return lambda q: agent.answer(client, df, history, q, model=model)


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Settings")
    provider = st.radio("Model provider", [GEMINI, CLAUDE], key="provider")
    key_name = "GEMINI_API_KEY" if provider == GEMINI else "ANTHROPIC_API_KEY"
    typed_key = st.text_input(f"{key_name}", type="password", key=f"key_{provider}",
                              help="Leave empty to use the environment variable of the same name.")
    api_key = typed_key.strip() or env_key(provider)
    default_model = gemini_agent.MODEL if provider == GEMINI else agent.MODEL
    model = st.text_input("Model", value=default_model, key=f"model_{provider}").strip() or default_model
    st.divider()
    uploaded = st.file_uploader("cleaned_issues.csv", type="csv", key="csv_upload")
    csv_path = st.text_input("...or path to the CSV", value=os.environ.get("HELPDESK_CSV", ""), key="csv_path")
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("responder", None)
        st.session_state.pop("responder_sig", None)
        st.rerun()

# ------------------------------------------------------------------ main page
st.title("🎫 Help Desk Ticket Analysis")
st.caption("Ask questions about the ticket data in plain English. Numbers come from the CSV through pandas tools; charts are drawn by QuickChart.")

df, source = load_dataset(uploaded, csv_path)
if df is None:
    st.info("Upload `cleaned_issues.csv` in the sidebar, or type its path there.")
    st.stop()

if st.session_state.get("overview_sig") != st.session_state.get("df_sig"):
    st.session_state.overview = tools.query_tickets(df)
    st.session_state.overview_sig = st.session_state.get("df_sig")
ov = st.session_state.overview
res = ov["resolution_overall"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Tickets", f"{ov['total_rows_matched']:,}")
c2.metric("With valid resolution time", f"{res['rows_with_valid_duration']:,}")
c3.metric("Avg resolution (days)", f"{res['avg_days']:,.2f}" if res["avg_days"] is not None else "n/a")
c4.metric("Median resolution (days)", f"{res['median_days']:,.2f}" if res["median_days"] is not None else "n/a")
st.caption(f"Data: {source}")

if not api_key:
    st.warning(f"Paste your {key_name} in the sidebar to start chatting. "
               + ("Free key: https://aistudio.google.com/apikey" if provider == GEMINI else ""))
    st.stop()

# A new conversation starts whenever provider, model, key or data changes.
sig = (provider, model, hash(api_key), st.session_state.get("df_sig"))
if st.session_state.get("responder_sig") != sig:
    try:
        st.session_state.responder = make_responder(provider, api_key, model, df)
    except Exception as e:  # noqa: BLE001 - show setup problems in the page
        st.error(f"Could not start {provider}: {e}")
        st.stop()
    st.session_state.responder_sig = sig
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

if not st.session_state.messages:
    st.write("Try one of these:")
    cols = st.columns(3)
    for i, text in enumerate(EXAMPLES):
        if cols[i % 3].button(text, key=f"ex_{i}", use_container_width=True):
            st.session_state.pending = text
            st.rerun()

prompt = st.chat_input("Ask about the tickets...") or st.session_state.pop("pending", None)
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Analyzing the data..."):
            try:
                reply = st.session_state.responder(prompt)
            except Exception as e:  # noqa: BLE001 - keep the page alive on API/network errors
                msg = str(e)
                reply = f"**Error:** {msg[:500]}"
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    reply += "\n\nFree-tier limit reached. Wait a minute and ask again, or pick another model in the sidebar."
        st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
