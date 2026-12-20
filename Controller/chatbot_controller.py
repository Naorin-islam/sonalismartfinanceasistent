"""Phase 6: the RAG backend with persistent reply caching.

    from Controller import answer_question
    reply = answer_question("What documents do I need for a personal loan?")
"""
import json
import re
import time
from pathlib import Path

import config
from Controller import prompt_builder, router, safety

FALLBACK = (f"{prompt_builder.NO_INFO_PHRASE} {config.OFFICIAL_CONTACT}")
RATE_WORDS = r"\b(rate|rates|interest|fee|fees|charge|charges|commission|vat|profit)\b"

# Cacheable statuses (never cache transient errors or invalid_input).
CACHEABLE_STATUSES = {"answered", "location", "no_information", "refused", "clarify"}

# Resolve cache file safely even if config.py is from an older version.
DEFAULT_CACHE_PATH = Path(__file__).resolve().parent.parent / "storage" / "reply_cache.json"
_REPLY_CACHE: dict[str, dict] | None = None


def _cache_path() -> Path:
    return Path(getattr(config, "REPLY_CACHE_FILE", DEFAULT_CACHE_PATH))


def _cache_enabled() -> bool:
    return bool(getattr(config, "REPLY_CACHE_ENABLED", True))


def _cache_key(question: str) -> str:
    """Normalize a question so casing, extra spaces, or punctuation still hit the cache."""
    text = re.sub(r"\s+", " ", (question or "").strip().lower())
    return text.rstrip("?.!,;:")


def _load_cache() -> dict[str, dict]:
    global _REPLY_CACHE
    path = _cache_path()
    # Always reload from disk if file exists so multiple Streamlit sessions share cached answers.
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _REPLY_CACHE = data
                return _REPLY_CACHE
        except Exception:
            pass
    if _REPLY_CACHE is None:
        _REPLY_CACHE = {}
    return _REPLY_CACHE


def _save_cache(cache: dict[str, dict]) -> None:
    try:
        path = _cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def clear_cache() -> None:
    """Clear both in-memory and on-disk reply cache."""
    global _REPLY_CACHE
    _REPLY_CACHE = {}
    try:
        path = _cache_path()
        if path.exists():
            path.unlink()
    except Exception:
        pass


def _default_search(query):
    from Model.vector_store import search_chunks
    return search_chunks(query)


def _default_generate(system, user):
    from Model.llm import generate
    return generate(system, user)


def _default_locations(query):
    from Model.location_db import search_locations
    return search_locations(query)


def answer_question(question, history=None, *, search=None, generate=None,
                    find_locations=None, use_cache=None) -> dict:
    started = time.perf_counter()
    if use_cache is None:
        use_cache = _cache_enabled() and search is None and generate is None
    reply = _answer(
        question or "",
        history,
        search or _default_search,
        generate or _default_generate,
        find_locations or _default_locations,
        use_cache=use_cache,
    )
    reply.setdefault("sources", [])
    reply.setdefault("category", router.category(question or ""))
    reply["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return reply


def _answer(question, history, search, generate, find_locations, *, use_cache=False) -> dict:
    blocked = safety.check(question)
    if blocked:
        return blocked
    question = question.strip()

    # ---- 0. Reply cache (shared across all users & sessions on this PC) -------------
    cache_key = _cache_key(question)
    if use_cache and not history and cache_key:
        cache = _load_cache()
        if cache_key in cache:
            hit = dict(cache[cache_key])
            hit["cached"] = True
            return hit

    if router.route(question) == "location":
        reply = _location_answer(question, find_locations)
        if use_cache and not history and cache_key and reply.get("status") in CACHEABLE_STATUSES:
            cache = _load_cache()
            cache[cache_key] = reply
            _save_cache(cache)
        return reply

    # ---- 1. Retrieve -------------------------------------------------------------
    query = router.retrieval_query(question, history)
    try:
        chunks = search(query)
    except Exception as error:
        return {"status": "error", "route": "documents",
                "answer": "The knowledge base is not available right now, so I cannot answer safely.",
                "notice": str(error)}
    if not chunks:
        reply = {"status": "no_information", "route": "documents", "answer": FALLBACK}
        if use_cache and not history and cache_key:
            cache = _load_cache()
            cache[cache_key] = reply
            _save_cache(cache)
        return reply

    # ---- 2. Generate from the retrieved context only ---------------------------------
    context, used = prompt_builder.build_context(_unique(chunks))
    try:
        raw = generate(prompt_builder.SYSTEM_PROMPT, prompt_builder.build_user_prompt(question, context))
    except Exception as error:
        return {"status": "error", "route": "documents",
                "answer": "The language model is not available, so here are the most relevant passages "
                          "from the bank's documents:\n\n" + _passages_markdown(used[:2]),
                "sources": _sources(used[:2]), "notice": str(error)}

    # ---- 3. Check the answer ------------------------------------------------------------
    answer = _strip_no_info(raw or "")
    if len(answer) < 25:
        reply = {"status": "no_information", "route": "documents", "answer": FALLBACK}
    else:
        cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 0 < int(n) <= len(used)})
        sources = _sources([used[i - 1] for i in cited] if cited else used)
        notices = []
        unsupported = _unsupported_numbers(answer, context)
        if unsupported:
            notices.append("Some figures (" + ", ".join(unsupported[:3]) + ") could not be matched to the source "
                           "text. Please confirm them with the branch.")
        if re.search(RATE_WORDS, question.lower()) or re.search(RATE_WORDS, answer.lower()):
            notices.append("Rates and charges change from time to time. Please confirm the current figure "
                           "with your branch.")
        reply = {"status": "answered", "route": "documents", "answer": answer, "sources": sources}
        if notices:
            reply["notice"] = " ".join(notices)

    # ---- 4. Save reply to shared disk cache ------------------------------------------
    if use_cache and not history and cache_key and reply.get("status") in CACHEABLE_STATUSES:
        cache = _load_cache()
        cache[cache_key] = reply
        _save_cache(cache)

    return reply


# ------------------------------------------------------------------------------ helpers
_NO_INFO = re.compile(r"i (do not|don't) have (that|this|the) information[^.\n]*\.?(\s*\[\d+\])*", re.I)


def _strip_no_info(text):
    return _NO_INFO.sub("", text).strip()


def _unique(chunks):
    seen, out = set(), []
    for c in chunks:
        if c.get("chunk_id") not in seen:
            seen.add(c.get("chunk_id"))
            out.append(c)
    return out


def _sources(chunks):
    out, seen = [], set()
    for c in chunks:
        key = (c.get("title"), c.get("section"), c.get("page"))
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": c.get("title", ""), "section": c.get("section", ""), "url": c.get("url", ""),
                    "page": c.get("page"), "score": c.get("score")})
    return out


def _passages_markdown(chunks):
    return "\n\n".join(f"> {c['text'][:600].strip()}" for c in chunks)


_NUMBER = re.compile(r"(?<![\w\[])\d[\d,]*(?:\.\d+)?%?")


def _unsupported_numbers(answer, context):
    context_numbers = {n.replace(",", "").rstrip("%") for n in _NUMBER.findall(context)}
    missing = []
    for n in _NUMBER.findall(re.sub(r"\[\d+\]", "", answer)):
        value = n.replace(",", "").rstrip("%")
        if value and value not in context_numbers and n not in missing and len(value) > 1:
            missing.append(n)
    return missing


def _location_answer(question, find_locations):
    try:
        result = find_locations(question)
    except Exception as error:
        result = {"status": "error", "message": f"Location search is unavailable ({error})."}
    status = result.get("status")
    if status != "ok":
        answer = result.get("message", "Location search is unavailable.")
        if status == "not_found" and result.get("kind") == "atm":
            answer += " You can also ask for branches in the same area, for example 'branch in Gulshan'."
        return {"status": "no_information" if status == "not_found" else
                ("invalid_input" if status == "invalid_input" else "error"),
                "route": "location", "answer": answer, "locations": result}

    lines = []
    branches, atms = result.get("branches", []), result.get("atms", [])
    if branches:
        lines.append(f"**Branches** (showing {len(branches)} of {result.get('total_branches', len(branches))}):")
        for b in branches:
            extra = "; ".join(x for x in (f"Routing: {b['routing_number']}" if b.get("routing_number") else "",
                                           b.get("phone") or "") if x)
            lines.append(f"- **{b['branch_name'].title()}**, {b['address']} ({b['district']})"
                         + (f"  \n  {extra}" if extra else ""))
    if atms:
        if lines:
            lines.append("")
        lines.append(f"**ATMs** (showing {len(atms)} of {result.get('total_atms', len(atms))}):")
        for a in atms:
            where = a.get("related_branch") or ""
            place = where if a["district"].lower() in where.lower() else ", ".join(x for x in (where, a["district"]) if x)
            link = ""
            if a.get("latitude") and a.get("longitude"):
                link = f" [map](https://www.google.com/maps?q={a['latitude']},{a['longitude']})"
            lines.append(f"- **{a['atm_name']}**, {place}{link}")
    lines.append("\nOpening hours and services are not in the location list; please call the branch to confirm.")
    urls = sorted({x.get("source_url") for x in branches + atms if x.get("source_url")})
    return {"status": "location", "route": "location", "answer": "\n".join(lines), "locations": result,
            "sources": [{"title": "Official branch / ATM list", "section": "", "url": u, "page": None, "score": None}
                        for u in urls]}
