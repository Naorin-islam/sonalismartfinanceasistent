"""Read uploaded PDF or image files and answer bank-related questions locally."""

from __future__ import annotations

import base64
import io
import re
import time
from typing import Any

import config
from services.backend_client import BackendResponse, Source, STATUS_ERROR, STATUS_OK

BANK_KEYWORDS = re.compile(
    r"\b(sonali|bank|account|deposit|savings|fdr|dps|loan|credit|debit|card|"
    r"interest|rate|fee|charge|branch|atm|routing|cheque|check|remittance|"
    r"statement|balance|transfer|nominee|nid|kyc|tin|locker|emi|tenure|"
    r"circular|scheme|hajj|udyog|sme|nano|ewallet|esheba|taka|bdt|tk)\b",
    re.I,
)

MAX_DOC_CHARS = 6000


def _extract_pdf_text(raw_bytes: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = []
    for i, page in enumerate(reader.pages[:15], start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(f"[Page {i}]\n{txt}")
    return "\n\n".join(pages)


def _is_bank_related(text: str, question: str) -> bool:
    return bool(BANK_KEYWORDS.search(text) or BANK_KEYWORDS.search(question))


def answer_with_attachment(file_name: str, raw_bytes: bytes, question: str) -> BackendResponse:
    started = time.perf_counter()
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    question = (question or "").strip() or "Summarize the banking information in this file."

    # ---- PDF ---------------------------------------------------------------------
    if ext == "pdf":
        try:
            text = _extract_pdf_text(raw_bytes)
        except Exception as exc:
            return BackendResponse(
                status=STATUS_ERROR,
                message=f"Could not read PDF '{file_name}': {exc}",
                engine="Attachment reader",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        if not text:
            return BackendResponse(
                status=STATUS_OK,
                answer=(
                    f"I opened **{file_name}**, but it contains no selectable text "
                    "(it may be a scanned image PDF). Please upload a text-based PDF or clear text summary."
                ),
                engine="Attachment reader",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        if not _is_bank_related(text, question):
            return BackendResponse(
                status=STATUS_OK,
                answer=(
                    f"I checked **{file_name}**, and it doesn't appear to be related to banking or Sonali Bank PLC. "
                    "Please upload a banking document (such as a loan, deposit, circular, or card guideline)."
                ),
                engine="Attachment reader",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        snippet = text[:MAX_DOC_CHARS]
        system_prompt = (
            "You are the Sonali Bank PLC information assistant. Answer the user's question "
            "ONLY using the uploaded document text below. If the document asks for or shows "
            "sensitive personal secrets (PIN, OTP, password), remind the user never to share them. "
            "Keep your answer concise and factual."
        )
        user_prompt = f"Uploaded document ({file_name}):\n{snippet}\n\nQuestion: {question}"
        try:
            from Model.llm import generate
            answer = generate(system_prompt, user_prompt)
        except Exception as exc:
            return BackendResponse(
                status=STATUS_ERROR,
                answer=f"The local model is unavailable, so here is an excerpt from **{file_name}**:\n\n> {text[:600]}",
                message=str(exc),
                engine="Attachment reader",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        return BackendResponse(
            status=STATUS_OK,
            answer=answer,
            sources=[Source(title=file_name, category="Uploaded PDF", snippet=text[:220])],
            engine="Attachment + Ollama",
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    # ---- Image (PNG/JPG) ---------------------------------------------------------
    if ext in {"png", "jpg", "jpeg", "webp"}:
        # Try optional local vision model via Ollama if configured, else explain honestly.
        vision_model = getattr(config, "VISION_MODEL", "") or "llava"
        try:
            import requests
            b64 = base64.b64encode(raw_bytes).decode("ascii")
            resp = requests.post(
                f"{config.OLLAMA_URL}/api/chat",
                json={
                    "model": vision_model,
                    "stream": False,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are the Sonali Bank PLC assistant. Only answer if the image is "
                                "related to banking, financial documents, Sonali Bank, cards, cheques, "
                                "or forms. If unrelated, politely say so. Never repeat sensitive PIN/OTP values."
                            ),
                        },
                        {"role": "user", "content": question, "images": [b64]},
                    ],
                },
                timeout=config.LLM_TIMEOUT_SECONDS,
            )
            if resp.status_code == 200:
                answer = (resp.json().get("message") or {}).get("content", "").strip()
                if answer:
                    return BackendResponse(
                        status=STATUS_OK,
                        answer=answer,
                        sources=[Source(title=file_name, category="Uploaded Image")],
                        engine=f"Vision ({vision_model})",
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
        except Exception:
            pass

        return BackendResponse(
            status=STATUS_OK,
            answer=(
                f"I received your image **{file_name}**. Image reading requires a local vision model in Ollama. "
                f"To enable it, run `ollama pull {vision_model}` in PowerShell and ask again — "
                "or upload a text-based **PDF** instead (which works right away)."
            ),
            sources=[Source(title=file_name, category="Uploaded Image")],
            engine="Attachment reader",
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    return BackendResponse(
        status=STATUS_ERROR,
        message=f"Unsupported file type: .{ext}. Please upload a PDF or image (PNG/JPG).",
        engine="Attachment reader",
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
