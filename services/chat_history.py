"""Persistent multi-chat notebook storage (saved in storage/chat_history.json)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

HISTORY_FILE = Path(__file__).resolve().parent.parent / "storage" / "chat_history.json"


def _make_title(messages: list[dict[str, Any]]) -> str:
    for m in messages:
        if m.get("role") == "user" and str(m.get("content", "")).strip():
            text = " ".join(str(m["content"]).split())
            return (text[:36].rstrip() + "…") if len(text) > 36 else text
    return "New chat"


def load_chats() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def save_chats(chats: list[dict[str, Any]]) -> None:
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        HISTORY_FILE.write_text(json.dumps(chats, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def upsert_chat(chat_id: str | None, messages: list[dict[str, Any]]) -> str:
    """Save or update a chat notebook if it has at least one message. Returns chat_id."""
    if not messages:
        return chat_id or uuid.uuid4().hex[:10]
    chats = load_chats()
    cid = chat_id or uuid.uuid4().hex[:10]
    entry = {
        "id": cid,
        "title": _make_title(messages),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "messages": messages,
    }
    chats = [c for c in chats if c.get("id") != cid]
    chats.insert(0, entry)
    save_chats(chats[:50])  # keep up to 50 recent notebooks
    return cid


def delete_chat(chat_id: str) -> None:
    chats = [c for c in load_chats() if c.get("id") != chat_id]
    save_chats(chats)
