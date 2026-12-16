"""Streamlit UI for the shopping agent.  Run: uv run streamlit run src/app.py"""

import os
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import AIMessage

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

import setup_db  # noqa: E402
from agent import build_agent  # noqa: E402

st.set_page_config(page_title="Shopping Agent", page_icon="🛒", layout="centered")

SAMPLE_QUESTIONS = [
    "Find me organic honey under $20 with 4.5+ rating",
    "What are the best-rated coffees?",
    "Show me organic snacks under $10",
    "Which organic oils do you have?",
    "Cheapest dairy alternatives with 4.5+ rating",
    "Order the Organic Manuka Honey",
]


@st.cache_resource
def get_agent():
    if not Path(setup_db.DB_PATH).exists():
        setup_db.create_database()
    return build_agent()


def new_chat():
    st.session_state.messages = []
    st.session_state.thread_id = str(uuid.uuid4())


def queue_prompt(text: str):
    st.session_state.pending = text


def as_text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(
        b.get("text", "") if isinstance(b, dict) else str(b) for b in content
    )


if "messages" not in st.session_state:
    new_chat()

# ---------------- Sidebar ----------------
with st.sidebar:
    st.button("✏️ New chat", on_click=new_chat, use_container_width=True, type="primary")
    st.markdown("##### Try asking")
    for i, q in enumerate(SAMPLE_QUESTIONS):
        st.button(q, key=f"sample_{i}", on_click=queue_prompt, args=(q,), use_container_width=True)

# ---------------- Main ----------------
st.title("🛒 Shopping Agent")
st.caption("Ask me to find products, compare them, or place an order.")

if not os.getenv("GROQ_API_KEY"):
    st.error("GROQ_API_KEY is not set. Copy `.env.example` to `.env` and add your key.")
    st.stop()

agent = get_agent()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("e.g. find me organic honey under $20 with 4.5+ rating")
if prompt is None:
    prompt = st.session_state.pop("pending", None)

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        final = ""
        try:
            with st.status("Thinking…", expanded=False) as status:
                config = {"configurable": {"thread_id": st.session_state.thread_id}}
                for chunk in agent.stream(
                    {"messages": [{"role": "user", "content": prompt}]},
                    config,
                    stream_mode="updates",
                ):
                    for update in chunk.values():
                        if not isinstance(update, dict):
                            continue
                        for msg in update.get("messages", []):
                            if not isinstance(msg, AIMessage):
                                continue
                            if msg.tool_calls:
                                names = ", ".join(tc["name"] for tc in msg.tool_calls)
                                status.update(label=f"Running: {names}…")
                            elif msg.content:
                                final = as_text(msg.content)
                status.update(label="Done", state="complete")
        except Exception as e:  # e.g. rate limit, network, bad key
            final = f"Sorry, something went wrong: `{e}`"
        st.markdown(final or "_No response._")

    st.session_state.messages.append({"role": "assistant", "content": final})
