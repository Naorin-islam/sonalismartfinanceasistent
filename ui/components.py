"""Reusable Streamlit components for the Sonali Bank chatbot UI.

All rendering lives here so `app.py` stays a thin controller (state in, backend
call out). Components never call the backend themselves except through the
retry button, which only re-queues a question in session state.
"""

from __future__ import annotations

import html
import inspect
from datetime import datetime
from typing import Any

import streamlit as st

import config
from services.backend_client import BackendResponse

# --------------------------------------------------------------------------- #
# Small formatting helpers
# --------------------------------------------------------------------------- #

def _full_width(widget) -> dict[str, Any]:
    """Return the correct full-width argument for the installed Streamlit.

    Streamlit renamed ``use_container_width`` to ``width="stretch"``; supporting
    both keeps the app working across the versions in requirements.txt.
    """
    try:
        parameters = inspect.signature(widget).parameters
    except (TypeError, ValueError):
        return {}
    if "width" in parameters:
        return {"width": "stretch"}
    if "use_container_width" in parameters:
        return {"use_container_width": True}
    return {}


def _safe_url(url: Any) -> str | None:
    """Only allow http(s) links in the source list."""
    text = str(url or "").strip()
    if text.lower().startswith(("http://", "https://")):
        return text
    return None


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _time_label(iso_timestamp: str | None) -> str:
    if not iso_timestamp:
        return ""
    try:
        return datetime.fromisoformat(iso_timestamp).strftime("%H:%M")
    except ValueError:
        return ""


def _truncate(text: str, limit: int = 44) -> str:
    """Shorten a label on a word boundary so it reads naturally."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.;:—–-") + "…"


def message_from_response(
    question: str, response: BackendResponse
) -> dict[str, Any]:
    """Convert a BackendResponse into the dict stored in session history."""
    return {
        "role": "assistant",
        "content": response.answer,
        "sources": [
            {
                "title": s.title,
                "page": s.page,
                "category": s.category,
                "score": s.score,
                "url": s.url,
                "snippet": s.snippet,
            }
            for s in response.sources
        ],
        "status": response.status,
        "message": response.message,
        "engine": response.engine,
        "latency_ms": response.latency_ms,
        "question": question,
        "feedback": None,
        "ts": datetime.now().isoformat(timespec="seconds"),
    }


# --------------------------------------------------------------------------- #
# Header / sidebar / footer
# --------------------------------------------------------------------------- #

def render_hero() -> None:
    chips = "".join(
        f'<span class="sb-chip">{meta["icon"]} {_esc(meta["label"])}</span>'
        for meta in config.TOPIC_META.values()
    )
    st.markdown(
        f"""
        <div class="sb-hero">
            <div class="sb-eyebrow">{_esc(config.BANK_NAME)} · AI Assistant</div>
            <h1>{_esc(config.APP_TITLE)}</h1>
            <p>{_esc(config.APP_SUBTITLE)}</p>
            <div class="sb-chips">{chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _status_badge(status: dict[str, str]) -> None:
    mode = status.get("mode", "unavailable")
    dot_class = {"connected": "ok", "demo": "demo"}.get(mode, "bad")
    label = {
        "connected": "Backend connected",
        "demo": "Demo mode — sample answers",
        "unavailable": "Backend not connected",
    }.get(mode, "Backend not connected")

    st.markdown(
        f'<div class="sb-status"><span class="sb-dot {dot_class}"></span>'
        f"<span>{_esc(label)}</span></div>",
        unsafe_allow_html=True,
    )


def render_sidebar(status: dict[str, str], messages: list[dict[str, Any]], saved_chats: list[dict[str, Any]] | None = None, active_chat_id: str | None = None) -> dict[str, Any]:
    """Render the sidebar and return the actions the page should apply."""
    actions: dict[str, Any] = {"question": None, "clear": False, "reconnect": False, "load_chat": None, "delete_chat": None}

    with st.sidebar:
        st.markdown(
            f'<div class="sb-side-title">{_esc(config.BANK_NAME)}</div>',
            unsafe_allow_html=True,
        )
        st.markdown("### AI Assistant")
        _status_badge(status)

        if st.button("＋  New chat", key="sb_clear", **_full_width(st.button)):
            actions["clear"] = True

        if saved_chats:
            st.markdown('<div class="sb-side-title">Recent chats</div>', unsafe_allow_html=True)
            for chat in saved_chats[:12]:
                cid = chat.get("id", "")
                title = _truncate(chat.get("title", "Saved chat"), 28)
                prefix = "▶ " if cid == active_chat_id else "💬 "
                col_open, col_del = st.columns([5, 1])
                with col_open:
                    if st.button(prefix + title, key=f"chat_open_{cid}", help=chat.get("title", ""), **_full_width(st.button)):
                        actions["load_chat"] = cid
                with col_del:
                    if st.button("🗑", key=f"chat_del_{cid}", help="Delete this chat"):
                        actions["delete_chat"] = cid

        st.markdown('<div class="sb-side-title">Try a question</div>', unsafe_allow_html=True)
        for topic, meta in config.TOPIC_META.items():
            st.markdown(
                f"**{meta['icon']} {meta['label']}**",
                unsafe_allow_html=True,
            )
            for index, question in enumerate(config.SAMPLE_QUESTIONS[topic]):
                if st.button(
                    _truncate(question, 42),
                    key=f"sample_{topic}_{index}",
                    help=question,
                    **_full_width(st.button),
                ):
                    actions["question"] = question

        st.markdown('<div class="sb-side-title">About this chat</div>', unsafe_allow_html=True)
        with st.expander("Scope & limits", expanded=False):
            st.markdown(config.SCOPE_NOTICE)
            st.caption(config.LIMITATION_NOTICE)

        with st.expander("Connection details", expanded=False):
            st.caption(status.get("detail", ""))
            st.caption(f"Timeout: {config.BACKEND_TIMEOUT_SECONDS}s")
            if st.button("Reconnect backend", key="sb_reconnect", **_full_width(st.button)):
                actions["reconnect"] = True

        if messages:
            transcript = build_transcript(messages)
            st.download_button(
                "⬇  Download transcript",
                data=transcript,
                file_name=f"sonali-chat-{datetime.now():%Y%m%d-%H%M}.md",
                mime="text/markdown",
                key="sb_download",
                **_full_width(st.download_button),
            )

        st.markdown(
            f'<div class="sb-footer"><strong>{_esc(config.BANK_NAME)}</strong> · '
            "Academic prototype.<br>Information only — not connected to core "
            "banking or customer accounts.</div>",
            unsafe_allow_html=True,
        )

    return actions


def render_footer() -> None:
    st.markdown(
        f"""
        <div class="sb-footer">
            <strong>{_esc(config.BANK_NAME)}</strong> — {_esc(config.LIMITATION_NOTICE)}
        </div>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- #
# Empty state / starter prompts
# --------------------------------------------------------------------------- #

def render_empty_state() -> str | None:
    """Welcome panel with one-click starter questions. Returns a question."""
    picked: str | None = None

    st.markdown(
        '<div class="sb-section-label">Start a conversation</div>',
        unsafe_allow_html=True,
    )
    st.caption("Pick a suggestion, or type your own question below.")

    with st.container(key="suggestions"):
        for index, question in enumerate(config.STARTER_QUESTIONS):
            meta = config.TOPIC_META[_topic_for(question)]
            if st.button(
                f"{meta['icon']}   {meta['label']} — {question}",
                key=f"empty_{index}",
                **_full_width(st.button),
            ):
                picked = question
    return picked


def _topic_for(question: str) -> str:
    for topic, questions in config.SAMPLE_QUESTIONS.items():
        if question in questions:
            return topic
    return "deposit"


# --------------------------------------------------------------------------- #
# Messages
# --------------------------------------------------------------------------- #

def render_message(message: dict[str, Any], index: int) -> None:
    role = message.get("role", "assistant")
    with st.chat_message(role, avatar="👤" if role == "user" else "🏦"):
        if role == "user":
            st.markdown(message.get("content", ""))
            stamp = _time_label(message.get("ts"))
            if stamp:
                st.markdown(f'<div class="sb-meta">{stamp}</div>', unsafe_allow_html=True)
        else:
            render_assistant_body(message, index)


def render_assistant_body(message: dict[str, Any], index: int) -> None:
    status = message.get("status", "ok")
    answer = (message.get("content") or "").strip()
    note = (message.get("message") or "").strip()

    if status == "error":
        st.error(note or "Something went wrong while generating the answer.")
        if st.button("↻  Try again", key=f"retry_{index}"):
            messages = st.session_state.get("messages", [])
            if 0 <= index < len(messages) and messages[index].get("status") == "error":
                messages.pop(index)
            st.session_state.pending_question = message.get("question")
            st.session_state.pending_is_retry = True
            st.rerun()
        _render_meta(message)
        return

    if status == "no_answer":
        st.markdown(
            "**I couldn't answer that from the approved documents.**",
        )
        if note:
            st.caption(note)
        if answer:
            st.markdown(answer)
        if not note:
            st.caption(
                "Try a more specific question about deposits, loans, banking "
                "services or branch/ATM locations."
            )
        _render_meta(message)
        return

    if answer:
        st.markdown(answer)
    else:
        st.markdown("_The backend returned an empty answer._")

    render_sources(message.get("sources") or [])

    if note:
        st.markdown(f'<div class="sb-note">{_esc(note)}</div>', unsafe_allow_html=True)

    _render_meta(message)
    _render_feedback(message, index)


def render_sources(sources: list[dict[str, Any]]) -> None:
    if not sources:
        st.caption("No source references were returned for this answer.")
        return

    shown = sources[: config.MAX_SOURCES_SHOWN]
    with st.expander(f"📚 Sources · {len(sources)}", expanded=False):
        for source in shown:
            title = _esc(source.get("title", "Untitled source"))
            bits: list[str] = []
            if source.get("page") not in (None, ""):
                bits.append(f"page {_esc(source['page'])}")
            if source.get("category"):
                bits.append(_esc(str(source["category"]).title()))
            try:
                if source.get("score") is not None:
                    bits.append(f"relevance {float(source['score']) * 100:.0f}%")
            except (TypeError, ValueError):
                pass

            subtitle = " · ".join(bits) if bits else "source document"
            url = _safe_url(source.get("url"))
            title_html = (
                f'<a href="{_esc(url)}" target="_blank" rel="noopener">{title}</a>'
                if url
                else title
            )
            snippet = (
                f'<div class="sb-src-snippet">“{_esc(source["snippet"][:220])}”</div>'
                if source.get("snippet")
                else ""
            )
            st.markdown(
                f'<div class="sb-src"><div class="sb-src-title">{title_html}</div>'
                f'<div class="sb-src-sub">{subtitle}</div>{snippet}</div>',
                unsafe_allow_html=True,
            )
        if len(sources) > len(shown):
            st.caption(f"+{len(sources) - len(shown)} more source(s) not shown.")


def _render_meta(message: dict[str, Any]) -> None:
    parts = []
    engine = message.get("engine")
    if engine and engine != "Input validation":
        parts.append(_esc(engine))
    latency = message.get("latency_ms")
    if isinstance(latency, int) and latency > 0:
        parts.append(f"{latency / 1000:.1f}s")
    stamp = _time_label(message.get("ts"))
    if stamp:
        parts.append(stamp)
    if parts:
        st.markdown(
            f'<div class="sb-meta">{" · ".join(parts)}</div>',
            unsafe_allow_html=True,
        )


def _render_feedback(message: dict[str, Any], index: int) -> None:
    """Session-only thumbs feedback using Streamlit's native widget."""
    choice = st.feedback("thumbs", key=f"feedback_{index}")

    if choice is not None:
        value = "up" if choice == 1 else "down"
        if message.get("feedback") != value:
            message["feedback"] = value
        st.caption(
            "Thanks — noted for this session."
            if value == "up"
            else "Thanks — this helps the team review weak answers."
        )


# --------------------------------------------------------------------------- #
# Transcript export
# --------------------------------------------------------------------------- #

def build_transcript(messages: list[dict[str, Any]]) -> str:
    lines = [
        f"# {config.APP_TITLE} — chat transcript",
        "",
        f"_{datetime.now():%d %b %Y, %H:%M}_",
        "",
        f"> {config.SCOPE_NOTICE}",
        "",
    ]
    for message in messages:
        if message.get("role") == "user":
            lines.append(f"**You:** {message.get('content', '')}")
        else:
            status = message.get("status")
            if status == "error":
                lines.append(f"**Assistant (error):** {message.get('message', '')}")
            elif not (message.get("content") or "").strip():
                lines.append(f"**Assistant:** {message.get('message', 'No answer.')}")
            else:
                lines.append(f"**Assistant:** {message.get('content')}")
            for source in message.get("sources") or []:
                label = source.get("title", "Untitled")
                if source.get("page") is not None:
                    label += f", page {source['page']}"
                lines.append(f"  - source: {label}")
        lines.append("")

    lines.append(f"---\n_{config.LIMITATION_NOTICE}_")
    return "\n".join(lines)
