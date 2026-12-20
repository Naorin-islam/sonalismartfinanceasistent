"""
Adapter between the Streamlit UI and Member 5's RAG backend.

Design rules (Phase 7 boundary):
  * The UI never imports ChromaDB, Ollama, or prompt-building code.
  * Everything the UI knows about the backend is funnelled through `ask()`.
  * A missing or broken backend must never crash the app: the adapter reports a
    clear status and, if allowed, falls back to the demo backend.

The expected contract with Member 5 is::

    answer_question(question: str) -> dict
    {
        "answer":  str,                 # required
        "sources": list[dict] | list[str] | None,
        "status":  "ok" | "no_answer" | "error" | None,
        "message": str | None,          # optional user-facing note
    }

The adapter is deliberately forgiving: a plain string, a (answer, sources)
tuple, or an object with attributes are all accepted, because teammates will
ship slightly different shapes at first. All shapes are documented in
docs/FRONTEND_INTEGRATION_NOTES.md.
"""

from __future__ import annotations

import importlib
import inspect
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import config
from services import demo_backend

# --------------------------------------------------------------------------- #
# Data model returned to the UI
# --------------------------------------------------------------------------- #

STATUS_OK = "ok"
STATUS_NO_ANSWER = "no_answer"
STATUS_ERROR = "error"
VALID_STATUSES = {STATUS_OK, STATUS_NO_ANSWER, STATUS_ERROR}


@dataclass
class Source:
    """One citation shown under an assistant answer."""

    title: str
    page: int | None = None
    category: str | None = None
    score: float | None = None
    url: str | None = None
    snippet: str | None = None

    @property
    def label(self) -> str:
        """Compact one-line label used on source chips."""
        bits = [self.title]
        if self.page is not None:
            bits.append(f"p. {self.page}")
        if self.category:
            bits.append(str(self.category).title())
        return " · ".join(bits)

    @property
    def score_text(self) -> str | None:
        if self.score is None:
            return None
        try:
            return f"relevance {float(self.score) * 100:.0f}%"
        except (TypeError, ValueError):
            return None


@dataclass
class BackendResponse:
    """Normalised answer handed back to the UI layer."""

    answer: str = ""
    sources: list[Source] = field(default_factory=list)
    status: str = STATUS_OK
    message: str | None = None
    latency_ms: int = 0
    engine: str = ""
    raw: Any = None


# --------------------------------------------------------------------------- #
# Backend discovery
# --------------------------------------------------------------------------- #

def _import_backend() -> tuple[Callable[..., Any] | None, str, str]:
    """Locate Member 5's callable.

    Returns (callable, human_label, detail). ``callable`` is None when nothing
    usable was found; ``detail`` then explains what was tried.
    """
    env_module = os.getenv("SONALI_BACKEND_MODULE", "").strip()
    env_function = os.getenv("SONALI_BACKEND_FUNCTION", "").strip()

    modules = ([env_module] if env_module else []) + [
        m for m in config.BACKEND_MODULE_CANDIDATES if m != env_module
    ]
    functions = ([env_function] if env_function else []) + [
        f for f in config.BACKEND_FUNCTION_CANDIDATES if f != env_function
    ]

    problems: list[str] = []
    for module_name in modules:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError:
            problems.append(f"{module_name}: not found")
            continue
        except Exception as exc:  # import-time error inside their module
            problems.append(f"{module_name}: import failed ({exc})")
            continue

        for function_name in functions:
            candidate = getattr(module, function_name, None)
            if callable(candidate):
                return (
                    candidate,
                    f"{module_name}.{function_name}",
                    f"Connected to {module_name}.{function_name}",
                )

        problems.append(
            f"{module_name}: no callable in {functions}"
        )

    return None, "", "Backend not found. Tried " + "; ".join(problems)


_BACKEND: tuple[Callable[..., Any] | None, str, str] | None = None


def _get_backend() -> tuple[Callable[..., Any] | None, str, str]:
    """Load the backend once per process (Streamlit reruns are cheap)."""
    global _BACKEND
    if _BACKEND is None:
        _BACKEND = _import_backend()
    return _BACKEND


def reset_backend_cache() -> None:
    """Force re-discovery, e.g. after Member 5 installs their module."""
    global _BACKEND
    _BACKEND = None


def get_backend_status() -> dict[str, str]:
    """Small dict the sidebar renders as a health indicator."""
    backend, label, detail = _get_backend()
    if backend is not None:
        return {"mode": "connected", "label": label, "detail": detail}
    if config.DEMO_MODE_ENABLED:
        return {
            "mode": "demo",
            "label": "Demo backend",
            "detail": detail + ". Running with built-in demo answers.",
        }
    return {"mode": "unavailable", "label": "Backend unavailable", "detail": detail}


# --------------------------------------------------------------------------- #
# Normalisation helpers
# --------------------------------------------------------------------------- #

def _pick(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    return number


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _normalise_source(item: Any) -> Source | None:
    """Turn one citation of any plausible shape into a Source."""
    if item is None:
        return None

    if isinstance(item, str):
        text = item.strip()
        return Source(title=text) if text else None

    if isinstance(item, dict):
        title = _pick(
            item, "title", "name", "source", "file", "filename", "document", "doc"
        )
        page = _as_int(_pick(item, "page", "page_number", "page_no", "p"))
        category = _pick(item, "category", "topic", "type", "section")
        score = _as_float(
            _pick(item, "score", "relevance", "similarity", "distance", "rank")
        )
        url = _pick(item, "url", "link", "href")
        snippet = _pick(item, "snippet", "text", "content", "preview", "chunk")
        if title is None and snippet:
            title = str(snippet)[:60].strip()
        if title is None:
            return None
        return Source(
            title=str(title).strip(),
            page=page,
            category=str(category).strip() if category else None,
            score=score,
            url=str(url).strip() if url else None,
            snippet=str(snippet).strip() if snippet else None,
        )

    # Object with attributes (e.g. a Document or dataclass from Member 3/5).
    title = getattr(item, "title", None) or getattr(item, "name", None) or getattr(
        item, "source", None
    )
    metadata = getattr(item, "metadata", None)
    page = getattr(item, "page", None)
    if page is None and isinstance(metadata, dict):
        page = metadata.get("page")
    snippet = getattr(item, "page_content", None) or getattr(item, "text", None)
    if title is None and snippet:
        title = str(snippet)[:60].strip()
    if title is None:
        return None
    return Source(
        title=str(title).strip(),
        page=_as_int(page),
        category=str(metadata.get("category")).strip()
        if isinstance(metadata, dict) and metadata.get("category")
        else None,
        snippet=str(snippet).strip() if snippet else None,
    )


def _normalise_sources(value: Any) -> list[Source]:
    if not value:
        return []
    if isinstance(value, (str, bytes)):
        value = [value]
    if not isinstance(value, (list, tuple, set)):
        value = [value]

    sources: list[Source] = []
    for item in value:
        source = _normalise_source(item)
        if source is not None:
            sources.append(source)
    return sources


def normalise_result(raw: Any) -> BackendResponse:
    """Map any supported backend return value onto BackendResponse."""
    response = BackendResponse(raw=raw)

    # 1. Plain string
    if isinstance(raw, str):
        response.answer = raw.strip()
        response.status = STATUS_OK if response.answer else STATUS_NO_ANSWER
        return response

    # 2. Tuple / list of (answer, sources)
    if isinstance(raw, (tuple, list)) and raw and not isinstance(raw[0], dict):
        response.answer = str(raw[0]).strip() if raw[0] is not None else ""
        if len(raw) > 1:
            response.sources = _normalise_sources(raw[1])
        response.status = STATUS_OK if response.answer else STATUS_NO_ANSWER
        return response

    # 3. Dict
    if isinstance(raw, dict):
        answer = _pick(raw, "answer", "response", "reply", "text", "output", "result")
        response.answer = str(answer).strip() if answer is not None else ""
        response.sources = _normalise_sources(
            _pick(raw, "sources", "citations", "references", "documents", "contexts")
        )

        status = _pick(raw, "status", "state")
        if isinstance(status, str) and status.strip().lower() in VALID_STATUSES:
            response.status = status.strip().lower()
        elif response.answer:
            response.status = STATUS_OK
        else:
            response.status = STATUS_NO_ANSWER

        note = _pick(raw, "message", "note", "detail", "error")
        response.message = str(note).strip() if note else None

        if response.status == STATUS_OK and not response.answer:
            response.status = STATUS_NO_ANSWER
        if response.status == STATUS_ERROR and not response.answer:
            response.answer = ""
        return response

    # 4. Object with attributes
    if raw is not None:
        answer = (
            getattr(raw, "answer", None)
            or getattr(raw, "response", None)
            or getattr(raw, "text", None)
        )
        if answer is not None:
            response.answer = str(answer).strip()
            response.sources = _normalise_sources(
                getattr(raw, "sources", None) or getattr(raw, "citations", None)
            )
            status = getattr(raw, "status", None)
            response.status = (
                str(status).strip().lower()
                if isinstance(status, str) and status.strip().lower() in VALID_STATUSES
                else (STATUS_OK if response.answer else STATUS_NO_ANSWER)
            )
            response.message = getattr(raw, "message", None)
            return response

    # 5. Nothing usable
    response.status = STATUS_NO_ANSWER
    return response


# --------------------------------------------------------------------------- #
# Calling the backend
# --------------------------------------------------------------------------- #

def validate_question(question: str) -> str | None:
    """Return an error message, or None when the question is acceptable."""
    if not question or not question.strip():
        return "Please type a question first."
    if len(question.strip()) > config.MAX_MESSAGE_CHARS:
        return (
            f"That question is too long ({len(question.strip())} characters). "
            f"Please keep it under {config.MAX_MESSAGE_CHARS}."
        )
    return None


def _invoke(function: Callable[..., Any], question: str) -> Any:
    """Call Member 5's function, passing only what its signature accepts."""
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return function(question)

    params = list(signature.parameters.values())
    if any(p.kind is inspect.Parameter.VAR_POSITIONAL for p in params):
        return function(question)

    positional = [
        p
        for p in params
        if p.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    required_kw_only = [
        p
        for p in params
        if p.kind is inspect.Parameter.KEYWORD_ONLY and p.default is inspect.Parameter.empty
    ]
    required_positional = [
        p for p in positional if p.default is inspect.Parameter.empty
    ]
    extra_required = [
        p for p in required_kw_only if p.name != "question"
    ] + required_positional[1:]
    if extra_required:
        names = ", ".join(p.name for p in extra_required)
        raise TypeError(
            f"Backend function needs extra required arguments ({names}); "
            "the UI only supplies the question. Give them defaults or read them "
            "from config/env inside the backend."
        )

    if positional:
        return function(question)
    if "question" in signature.parameters:
        return function(question=question)
    if not params:
        raise TypeError(
            "Backend function takes no arguments; it should accept the question string."
        )
    return function(question)


def _call_with_timeout(function: Callable[..., Any], question: str, timeout: int) -> Any:
    """Run the backend in a daemon thread so a hung model cannot freeze the UI."""
    box: dict[str, Any] = {}

    def worker() -> None:
        try:
            box["value"] = _invoke(function, question)
        except BaseException as exc:  # keep the original error for the UI
            box["error"] = exc

    thread = threading.Thread(target=worker, name="chatbot-backend-call", daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(
            f"The backend did not respond within {timeout} seconds. "
            "The local model may still be loading."
        )
    if "error" in box:
        raise box["error"]
    return box.get("value")


def ask(question: str, *, prefer_demo: bool = False) -> BackendResponse:
    """Ask the chatbot a question and return a normalised response.

    Never raises: all failures become an ``error`` response with a readable
    message, so the UI always has something to render.
    """
    started = time.perf_counter()
    question = (question or "").strip()

    problem = validate_question(question)
    if problem:
        return BackendResponse(
            status=STATUS_ERROR,
            message=problem,
            engine="Input validation",
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    if not prefer_demo:
        function, label, detail = _get_backend()
        if function is not None:
            try:
                raw = _call_with_timeout(
                    function, question, config.BACKEND_TIMEOUT_SECONDS
                )
            except TimeoutError as exc:
                return BackendResponse(
                    status=STATUS_ERROR,
                    message=str(exc),
                    engine=label,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )
            except Exception as exc:  # backend bug: report, do not crash the page
                return BackendResponse(
                    status=STATUS_ERROR,
                    message=f"The answer service failed: {exc}",
                    engine=label,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )

            response = normalise_result(raw)
            response.engine = label
            response.latency_ms = int((time.perf_counter() - started) * 1000)
            if response.status == STATUS_NO_ANSWER and not response.message:
                response.message = (
                    "I could not find this in the approved documents. "
                    "Try rephrasing the question or ask about another topic."
                )
            return response

    if config.DEMO_MODE_ENABLED or prefer_demo:
        try:
            raw = demo_backend.answer_question(question)
        except Exception as exc:
            return BackendResponse(
                status=STATUS_ERROR,
                message=f"Demo backend failed: {exc}",
                engine="Demo backend",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        response = normalise_result(raw)
        response.engine = "Demo backend"
        response.latency_ms = int((time.perf_counter() - started) * 1000)
        return response

    return BackendResponse(
        status=STATUS_ERROR,
        message=(
            "The chatbot backend is not connected yet. Member 5's "
            "answer_question() module was not found."
        ),
        engine="No backend",
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
