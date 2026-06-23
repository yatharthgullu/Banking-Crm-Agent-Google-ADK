"""Streamlit chat UI for the Banking CRM Agent.

A secondary demo interface (ADK web is primary). Wraps the ADK InMemoryRunner,
reuses a single session across turns for multi-turn follow-ups, and renders an
intermediate "Agent Trace" of sub-agent / tool calls.

Run:
    streamlit run ui/app.py
"""
import asyncio

import streamlit as st
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part

from banking_crm_agent.agent import root_agent

st.set_page_config(page_title="Banking CRM — AI Assistant", layout="wide")

QUICK_QUERIES = [
    "Find high-value customers for personal loan cross-sell and generate WhatsApp messages for top 5",
    "Salaried customers earning above ₹70,000 with no mutual fund SIP — generate cross-sell messages",
    "Customers with personal loans more than 80% repaid — pitch top-up loan",
    "Customers not contacted in 45+ days with credit score above 700",
]


def _new_session():
    """Create a fresh ADK session and reset chat history."""
    session = asyncio.run(
        st.session_state.runner.session_service.create_session(
            app_name=root_agent.name, user_id="rm_streamlit"
        )
    )
    st.session_state.session_id = session.id
    st.session_state.messages = []


async def _run_turn(runner: InMemoryRunner, session_id: str, prompt: str):
    """Run one turn and return (final_response, trace)."""
    trace: list[str] = []
    final_response = ""
    async for event in runner.run_async(
        user_id="rm_streamlit",
        session_id=session_id,
        new_message=Content(role="user", parts=[Part(text=prompt)]),
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "function_call", None):
                    trace.append(f"-> call: {part.function_call.name}")
                elif getattr(part, "function_response", None):
                    trace.append(f"<- response: {part.function_response.name}")
        if event.is_final_response() and event.content and event.content.parts:
            final_response = event.content.parts[0].text or final_response
    return final_response, trace


# --- One-time session-state initialization ---
if "runner" not in st.session_state:
    st.session_state.runner = InMemoryRunner(agent=root_agent, app_name=root_agent.name)
if "session_id" not in st.session_state:
    _new_session()

# --- Sidebar ---
with st.sidebar:
    st.header("Relationship Manager")
    rm_name = st.text_input("RM Name", value="Priya Sharma")

    st.divider()
    st.subheader("Quick Queries")
    selected = st.selectbox("Pick a use case", QUICK_QUERIES)
    use_query = st.button("Use this query")

    st.divider()
    if st.button("New Conversation"):
        _new_session()
        st.rerun()

# --- Header ---
st.title("🏦 Banking CRM — AI Assistant")
st.caption("Natural-language customer targeting & personalized WhatsApp outreach (Google ADK)")

# --- Render chat history ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("trace"):
            with st.expander("Agent Trace"):
                for line in msg["trace"]:
                    st.text(line)

# --- Determine the prompt ---
prompt = st.chat_input("Ask about your customers...")
if use_query:
    prompt = f"{selected} (RM name: {rm_name})"

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Agent is thinking..."):
            final_response, trace = asyncio.run(
                _run_turn(
                    st.session_state.runner,
                    st.session_state.session_id,
                    prompt,
                )
            )

        st.markdown(final_response)
        if trace:
            with st.expander("Agent Trace"):
                for line in trace:
                    st.text(line)

    st.session_state.messages.append(
        {"role": "assistant", "content": final_response, "trace": trace}
    )
