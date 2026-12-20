"""Central configuration for the Sonali Bank AI Chatbot (merged project).

Combines Phase 4-6 RAG/Ollama/ChromaDB settings with Phase 7 Streamlit UI settings.
Every value can be overridden with an environment variable.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


# --------------------------------------------------------------------------- #
# Data files & local stores
# --------------------------------------------------------------------------- #
SOURCE_REGISTER = ROOT / "data" / "source_register.csv"
RAW_DIR = ROOT / "data" / "raw"
CHUNKS_FILE = ROOT / "data" / "processed" / "chunks.json"
INGEST_REPORT = ROOT / "data" / "processed" / "ingestion_report.json"
BRANCHES_CSV = ROOT / "data" / "locations" / "branches.csv"
ATMS_CSV = ROOT / "data" / "locations" / "atms.csv"

CHROMA_DIR = Path(_env("CHROMA_DIR", str(ROOT / "storage" / "chroma")))
COLLECTION_NAME = _env("COLLECTION_NAME", "sonali_bank_docs")
LOCATIONS_DB = Path(_env("LOCATIONS_DB", str(ROOT / "storage" / "locations.db")))
REPLY_CACHE_FILE = Path(_env("REPLY_CACHE_FILE", str(ROOT / "storage" / "reply_cache.json")))
REPLY_CACHE_ENABLED = _env("REPLY_CACHE_ENABLED", "1").strip().lower() not in {"0", "false", "no", "off"}

# --------------------------------------------------------------------------- #
# Phase 3: Chunking
# --------------------------------------------------------------------------- #
CHUNK_SIZE_WORDS = int(_env("CHUNK_SIZE_WORDS", "160"))
CHUNK_OVERLAP_WORDS = int(_env("CHUNK_OVERLAP_WORDS", "40"))
MIN_CHUNK_WORDS = int(_env("MIN_CHUNK_WORDS", "12"))

# --------------------------------------------------------------------------- #
# Phase 4: Retrieval (ChromaDB)
# --------------------------------------------------------------------------- #
EMBEDDING_MODEL = _env("EMBEDDING_MODEL", "default")
TOP_K = int(_env("TOP_K", "4"))
MIN_SCORE = float(_env("MIN_SCORE", "0.30"))

# --------------------------------------------------------------------------- #
# Phase 5: Language Model (Ollama) - supports both LLM_* and OLLAMA_* env vars
# --------------------------------------------------------------------------- #
OLLAMA_URL = _env("OLLAMA_URL", _env("OLLAMA_HOST", "http://localhost:11434"))
LLM_MODEL = _env("LLM_MODEL", _env("OLLAMA_MODEL", "qwen2.5:7b"))
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", _env("OLLAMA_TEMPERATURE", "0")))
LLM_TIMEOUT_SECONDS = int(_env("LLM_TIMEOUT_SECONDS", "300"))
LLM_MAX_TOKENS = int(_env("LLM_MAX_TOKENS", _env("OLLAMA_MAX_OUTPUT_TOKENS", "512")))

# --------------------------------------------------------------------------- #
# Phase 6: RAG Answer Rules
# --------------------------------------------------------------------------- #
MAX_QUESTION_CHARS = 500
MAX_CONTEXT_CHARS = 6000
HISTORY_TURNS = 2

OFFICIAL_CONTACT = (
    "Please contact your nearest Sonali Bank branch or the official website "
    "(www.sonalibank.com.bd) for confirmed information."
)

# --------------------------------------------------------------------------- #
# Phase 7: Streamlit UI & Backend Discovery
# --------------------------------------------------------------------------- #
BANK_NAME = "Sonali Bank PLC"
APP_TITLE = "Sonali Bank AI Assistant"
APP_SUBTITLE = (
    "Ask about deposits, loans, banking services or branch & ATM locations. "
    "Answers are generated from approved public documents."
)
PAGE_ICON = "🏦"

SCOPE_NOTICE = (
    "This assistant shares general, publicly available information only. "
    "It is **not** connected to core banking or customer accounts and cannot "
    "view balances, transactions, loan approvals or personal records."
)
LIMITATION_NOTICE = (
    "Prototype for academic use. Always confirm rates, fees, eligibility and "
    "branch details with an official Sonali Bank source before acting on them."
)

BACKEND_MODULE_CANDIDATES = [
    "backend.chatbot",
    "backend.rag",
    "backend.rag_backend",
    "chatbot_backend",
    "rag_backend",
    "chatbot",
]
BACKEND_FUNCTION_CANDIDATES = [
    "answer_question",
    "ask_question",
    "get_answer",
    "ask",
    "chat",
    "generate_answer",
]

DEMO_MODE_ENABLED = _env("SONALI_DEMO_MODE", "1").strip().lower() not in {
    "0", "false", "no", "off",
}
BACKEND_TIMEOUT_SECONDS = int(_env("SONALI_BACKEND_TIMEOUT", "90"))

MAX_MESSAGE_CHARS = 1000
MAX_SOURCES_SHOWN = 5
SHOW_DEV_DETAILS = _env("SONALI_SHOW_DEV_DETAILS", "0").strip().lower() in {
    "1", "true", "yes", "on",
}

TOPIC_META = {
    "deposit": {"icon": "💰", "label": "Deposits"},
    "loan": {"icon": "🏦", "label": "Loans"},
    "service": {"icon": "🧾", "label": "Banking services"},
    "location": {"icon": "📍", "label": "Branch & ATM"},
}

SAMPLE_QUESTIONS: dict[str, list[str]] = {
    "deposit": [
        "What types of deposit accounts does Sonali Bank offer?",
        "What documents are usually needed to open a savings account?",
        "How does a fixed deposit account work?",
    ],
    "loan": [
        "What loan products does Sonali Bank provide?",
        "What are the general eligibility conditions for a personal loan?",
        "How do I apply for a SME or business loan?",
    ],
    "service": [
        "Which banking services are available to customers?",
        "How can I use mobile or internet banking?",
        "What should I do if my debit card is lost?",
    ],
    "location": [
        "Where can I find a Sonali Bank branch in Dhaka?",
        "How do I locate the nearest ATM?",
        "Which branches are open in my district?",
    ],
}

STARTER_QUESTIONS = [
    "What types of deposit accounts does Sonali Bank offer?",
    "What loan products does Sonali Bank provide?",
    "Which banking services are available to customers?",
    "Where can I find a Sonali Bank branch in Dhaka?",
]
