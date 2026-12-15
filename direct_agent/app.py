"""Help Desk analytics dashboard with automatic charts and an optional AI chat assistant."""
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
    "Create a bar chart showing monthly ticket trends.",
    "Generate a report on High priority tickets.",
    "What is the average resolution time?",
]


def env_key(provider):
    if provider == GEMINI:
        return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    return os.environ.get("ANTHROPIC_API_KEY") or ""


def load_dataset(uploaded, path):
    """Return (dataframe, source label), loading only when the source changes."""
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
    if provider == GEMINI:
        from google import genai
        chat = gemini_agent.new_chat(genai.Client(api_key=key), df, model=model)
        return lambda question: gemini_agent.ask(chat, question)
    import anthropic
    client, history = anthropic.Anthropic(api_key=key), []
    return lambda question: agent.answer(client, df, history, question, model=model)


@st.cache_data(show_spinner=False)
def cached_chart(chart_type, title, labels, values):
    """Cache QuickChart URLs so chat reruns do not repeatedly regenerate charts."""
    return tools.create_chart(chart_type, title, list(labels), list(values))


def show_auto_chart(dataframe, column, title, chart_type="bar", limit=10):
    if column not in dataframe.columns:
        return False
    series = dataframe[column].astype(str).str.strip()
    series = series.replace({"": "Unknown", "nan": "Unknown", "None": "Unknown"})
    counts = series.value_counts().head(limit)
    if counts.empty:
        return False
    result = cached_chart(chart_type, title, tuple(counts.index.tolist()), tuple(counts.values.tolist()))
    if isinstance(result, dict) and result.get("url"):
        st.image(result["url"], use_container_width=True)
        return True
    st.warning(f"Could not draw {title}: {result.get('error', 'Unknown chart error') if isinstance(result, dict) else 'Unknown chart error'}")
    return False


# Sidebar settings and data upload
with st.sidebar:
    st.header("Settings")
    provider = st.radio("Model provider", [GEMINI, CLAUDE], key="provider")
    key_name = "GEMINI_API_KEY" if provider == GEMINI else "ANTHROPIC_API_KEY"
    typed_key = st.text_input(
        key_name, type="password", key=f"key_{provider}",
        help="The key stays in this browser session. Do not put API keys in GitHub."
    )
    api_key = typed_key.strip() or env_key(provider)
    default_model = gemini_agent.MODEL if provider == GEMINI else agent.MODEL
    model = st.text_input("Model", value=default_model, key=f"model_{provider}").strip() or default_model
    st.divider()
    uploaded = st.file_uploader("Upload cleaned_issues.csv", type=["csv"], key="csv_upload")
    csv_path = st.text_input("...or path to the CSV", value=os.environ.get("HELPDESK_CSV", ""), key="csv_path")
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("responder", None)
        st.session_state.pop("responder_sig", None)
        st.rerun()

# Main dashboard
st.title("🎫 Help Desk Ticket Analysis")
st.caption("Interactive ticket analytics with automatic KPI cards, bar charts, pie charts and an optional AI assistant.")

try:
    df, source = load_dataset(uploaded, csv_path)
except Exception as exc:
    st.error(f"Could not read the dataset: {exc}")
    st.info("Upload the original cleaned_issues.csv file. It must contain issue_created and issue_resolution_date columns.")
    st.stop()

if df is None:
    st.info("Upload cleaned_issues.csv in the sidebar to view the dashboard.")
    st.stop()

if st.session_state.get("overview_sig") != st.session_state.get("df_sig"):
    st.session_state.overview = tools.query_tickets(df)
    st.session_state.overview_sig = st.session_state.get("df_sig")
ov = st.session_state.overview
resolution = ov["resolution_overall"]

st.caption(f"Dataset: {source}  |  {len(df):,} records")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Tickets", f"{ov['total_rows_matched']:,}")
k2.metric("With Valid Resolution Time", f"{resolution['rows_with_valid_duration']:,}")
k3.metric("Average Resolution (Days)", f"{resolution['avg_days']:,.2f}" if resolution["avg_days"] is not None else "N/A")
k4.metric("Median Resolution (Days)", f"{resolution['median_days']:,.2f}" if resolution["median_days"] is not None else "N/A")

st.divider()
st.subheader("📊 Ticket Overview")
left, right = st.columns(2)
with left:
    show_auto_chart(df, "issue_priority", "Tickets by Priority", "pie")
with right:
    show_auto_chart(df, "issue_status", "Tickets by Status", "pie")

left, right = st.columns(2)
with left:
    show_auto_chart(df, "issue_type", "Tickets by Issue Type", "bar")
with right:
    show_auto_chart(df, "issue_proj", "Top 10 Projects by Tickets", "bar", limit=10)

if "created" in df.columns and df["created"].notna().any():
    monthly = df.loc[df["created"].notna()].assign(month=df.loc[df["created"].notna(), "created"].dt.to_period("M").astype(str))
    month_counts = monthly["month"].value_counts().sort_index()
    if not month_counts.empty:
        st.subheader("📅 Monthly Ticket Volume")
        monthly_result = cached_chart("bar", "Tickets Created by Month", tuple(month_counts.index.tolist()), tuple(month_counts.values.tolist()))
        if isinstance(monthly_result, dict) and monthly_result.get("url"):
            st.image(monthly_result["url"], use_container_width=True)
        else:
            st.warning("Monthly chart could not be generated.")

st.caption("Charts are generated automatically from the uploaded dataset. Only bar and pie charts are used.")
st.divider()
st.subheader("🤖 Ask the AI Assistant")
st.caption("Ask questions about priorities, ticket status, resolution times, projects or trends.")

if not api_key:
    st.info(f"To enable AI chat, paste your {key_name} in the sidebar. The dashboard charts above work without an API key.")
else:
    sig = (provider, model, hash(api_key), st.session_state.get("df_sig"))
    if st.session_state.get("responder_sig") != sig:
        try:
            st.session_state.responder = make_responder(provider, api_key, model, df)
        except Exception as exc:
            st.error(f"Could not start {provider}: {exc}")
            st.stop()
        st.session_state.responder_sig = sig
        st.session_state.messages = []

    for message in st.session_state.get("messages", []):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if not st.session_state.get("messages"):
        st.write("Try one of these questions:")
        cols = st.columns(3)
        for i, example in enumerate(EXAMPLES):
            if cols[i % 3].button(example, key=f"example_{i}", use_container_width=True):
                st.session_state.pending = example
                st.rerun()

    prompt = st.chat_input("Ask a question about the tickets...") or st.session_state.pop("pending", None)
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Analyzing the ticket data..."):
                try:
                    reply = st.session_state.responder(prompt)
                except Exception as exc:
                    msg = str(exc)
                    reply = f"**Error:** {msg[:500]}"
                    if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                        reply += "\n\nFree-tier limit reached. Wait a little and try again."
                st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
