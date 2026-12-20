"""
Sonali Bank AI Chatbot — Streamlit chat interface (Phase 7, upgraded).

Features:
  * Persistent reply cache (instant answers for repeated questions)
  * Gemini-style saved chat notebooks ("+ New chat" keeps old chats in sidebar)
  * PDF & image upload directly in the chat bar (for banking documents)
"""

from __future__ import annotations

import uuid
from datetime import datetime

import streamlit as st

import config
from Model.attachment_reader import answer_with_attachment
from services import ask
from services.backend_client import get_backend_status, reset_backend_cache, validate_question
from services.chat_history import delete_chat, load_chats, upsert_chat
from ui import components, theme

st.set_page_config(
    page_title=config.APP_TITLE,
    page_icon=config.PAGE_ICON,
    layout="centered",
    initial_sidebar_state="expanded",
)

theme.inject()


def init_state() -> None:
    state = st.session_state
    state.setdefault("chat_id", uuid.uuid4().hex[:10])
    state.setdefault("messages", [])
    state.setdefault("pending_question", None)
    state.setdefault("pending_is_retry", False)


def _save_current_chat() -> None:
    if st.session_state.messages:
        st.session_state.chat_id = upsert_chat(st.session_state.chat_id, st.session_state.messages)


def handle_question(question: str | None, *, record_user: bool = True, uploaded_file=None) -> None:
    question = (question or "").strip()
    if not question and uploaded_file is None:
        return

    if not question and uploaded_file is not None:
        question = f"Please explain the banking details in {uploaded_file.name}."

    problem = validate_question(question)
    if problem:
        st.toast(problem, icon="⚠️")
        return

    messages: list[dict] = st.session_state.messages

    if record_user:
        label = f"📎 **{uploaded_file.name}**\n\n{question}" if uploaded_file is not None else question
        messages.append(
            {
                "role": "user",
                "content": label,
                "ts": datetime.now().isoformat(timespec="seconds"),
            }
        )
        with st.chat_message("user", avatar="👤"):
            st.markdown(label)

    with st.chat_message("assistant", avatar="🏦"):
        if uploaded_file is not None:
            with st.spinner(f"Reading {uploaded_file.name}…"):
                response = answer_with_attachment(
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    question,
                )
        else:
            with st.spinner("Searching approved documents…"):
                response = ask(question)

    messages.append(components.message_from_response(question, response))
    _save_current_chat()
    st.rerun()


init_state()
backend_status = get_backend_status()
saved_chats = load_chats()

actions = components.render_sidebar(
    backend_status,
    st.session_state.messages,
    saved_chats=saved_chats,
    active_chat_id=st.session_state.chat_id,
)

if actions["reconnect"]:
    reset_backend_cache()
    st.toast("Re-checking the backend connection…", icon="🔄")
    st.rerun()

if actions["clear"]:
    # Save current notebook before opening a fresh one (nothing vanishes!)
    _save_current_chat()
    st.session_state.chat_id = uuid.uuid4().hex[:10]
    st.session_state.messages = []
    st.session_state.pending_question = None
    st.session_state.pending_is_retry = False
    st.toast("Started a new chat. Previous chat is saved in the sidebar.", icon="📝")
    st.rerun()

if actions.get("load_chat"):
    _save_current_chat()
    target = next((c for c in load_chats() if c.get("id") == actions["load_chat"]), None)
    if target:
        st.session_state.chat_id = target["id"]
        st.session_state.messages = list(target.get("messages", []))
        st.session_state.pending_question = None
        st.session_state.pending_is_retry = False
        st.rerun()

if actions.get("delete_chat"):
    del_id = actions["delete_chat"]
    delete_chat(del_id)
    if del_id == st.session_state.chat_id:
        st.session_state.chat_id = uuid.uuid4().hex[:10]
        st.session_state.messages = []
    st.toast("Chat deleted.", icon="🗑")
    st.rerun()

if actions["question"]:
    st.session_state.pending_question = actions["question"]
    st.session_state.pending_is_retry = False

components.render_hero()

if not st.session_state.messages:
    picked = components.render_empty_state()
    if picked:
        st.session_state.pending_question = picked

for index, message in enumerate(st.session_state.messages):
    components.render_message(message, index)

pending = st.session_state.pending_question
is_retry = st.session_state.pending_is_retry
st.session_state.pending_question = None
st.session_state.pending_is_retry = False
if pending:
    handle_question(pending, record_user=not is_retry)

# Composer with built-in 📎 file upload icon (Streamlit >= 1.43) + safe fallback.
try:
    user_input = st.chat_input(
        "Ask about deposits, loans, services, branches — or attach a PDF/image…",
        accept_file=True,
        file_type=["pdf", "png", "jpg", "jpeg"],
    )
    if user_input:
        text = user_input.text if hasattr(user_input, "text") else str(user_input)
        files = getattr(user_input, "files", None) or []
        handle_question(text, uploaded_file=files[0] if files else None)
except TypeError:
    attached = st.file_uploader(
        "📎 Attach bank PDF or image (optional)",
        type=["pdf", "png", "jpg", "jpeg"],
        key="fallback_uploader",
    )
    prompt = st.chat_input("Ask about deposits, loans, services or branch locations…")
    if prompt:
        handle_question(prompt, uploaded_file=attached)

if st.session_state.messages:
    components.render_footer()
