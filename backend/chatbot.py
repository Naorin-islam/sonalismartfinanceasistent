"""Bridge between the Phase 7 Streamlit UI (`services/backend_client.py`)
and the Phase 6 RAG backend (`Controller/chatbot_controller.py`).
"""

from __future__ import annotations

from typing import Any

from Controller.chatbot_controller import answer_question as _rag_answer

_STATUS_MAP = {
    "answered": "ok",
    "location": "ok",
    "refused": "ok",
    "clarify": "ok",
    "no_information": "no_answer",
    "invalid_input": "error",
    "error": "error",
}


def answer_question(question: str, history: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Run the RAG backend and normalize the response for the Streamlit UI."""
    reply = _rag_answer(question, history=history)
    raw_status = str(reply.get("status", "answered")).strip().lower()
    ui_status = _STATUS_MAP.get(raw_status, "ok")

    notice = reply.get("notice")
    if reply.get("cached"):
        notice = f"⚡ Served from cache. {notice}" if notice else "⚡ Served from cache."

    return {
        "answer": reply.get("answer", ""),
        "sources": reply.get("sources") or [],
        "status": ui_status,
        "message": notice or None,
        "route": reply.get("route"),
        "category": reply.get("category"),
        "latency_ms": reply.get("latency_ms"),
    }
