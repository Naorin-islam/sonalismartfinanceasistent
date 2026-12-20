# Phase 6: RAG backend and answer rules (Member 5)

The backend is one function. The Streamlit view (Phase 7) calls it and only displays the result.

```python
from Controller import answer_question

reply = answer_question("What documents do I need for a personal loan?", history=[])
```

`history` is optional: a list of `{"role": "user" | "assistant", "content": str}` used to understand
short follow-up questions ("and the tenure?").

## What comes back

| Field | Type | Meaning |
|---|---|---|
| `status` | str | `answered`, `no_information`, `location`, `refused`, `clarify`, `invalid_input` or `error` |
| `answer` | str | Markdown to show the user (always present, never empty) |
| `sources` | list | `{"title", "section", "url", "page", "score"}` for the documents that support the answer |
| `route` | str | `documents`, `location`, `safety` or `small_talk` |
| `category` | str or None | `deposit`, `loan` or `service` (guessed from the question) |
| `notice` | str, optional | caution to show under the answer (unverified figures, rates change, technical error) |
| `locations` | dict, optional | the raw branch/ATM search result (location route) |
| `latency_ms` | float | time taken |

## Flow

```
question
  │
  ├─ 1. Safety rules (Controller/safety.py) ── empty / too long ────────────► invalid_input
  │                                          ├─ PIN, OTP, card number ───────► refused (warning)
  │                                          ├─ balance, transfer, approve loan ► refused (scope)
  │                                          ├─ "hi", "thanks" ──────────────► answered (greeting)
  │                                          ├─ "loan" (too broad) ──────────► clarify (examples)
  │                                          └─ Islami banking (no data) ─────► no_information
  │
  ├─ 2. Router (Controller/router.py) ── "ATM in Sylhet", "branch near ..." ──► SQLite location search
  │                                                                             (Model/location_db.py)
  │                                                                             → list built from records,
  │                                                                               no language model
  ├─ 3. Retrieval: ChromaDB top 4 chunks with cosine score ≥ 0.30 (Model/vector_store.py)
  │        nothing relevant ─────────────────────────────────────────────────► no_information (fallback)
  │        knowledge base missing ───────────────────────────────────────────► error
  │
  ├─ 4. Prompt (Controller/prompt_builder.py): system rules + numbered passages [1]..[n] (≤ 6,000 chars)
  ├─ 5. Qwen2.5:7B through Ollama, temperature 0 (Model/llm.py)
  │        Ollama down / model missing / timeout ─► error + the most relevant passages shown instead
  │
  └─ 6. Answer checks (Controller/chatbot_controller.py)
           empty, or "I don't have that information" only ─► no_information (fallback)
           cited [n] → sources; figures not found in the passages → notice
           question or answer about rates, fees, charges → "confirm with the branch" notice
```

## The answer rules (system prompt)

1. Use only the numbered passages; no outside knowledge.
2. If no passage answers the question, say exactly "I don't have that information in the Sonali Bank documents I can use."
3. Never invent or estimate amounts, rates, fees, limits, dates, eligibility or documents; copy figures exactly.
4. Cite passages as [1], [2].
5. Translate Bangla passages into English.
6. No PINs, OTPs, passwords or card numbers; no account data; no loan approvals or promises.
7. English, about 150 words at most, bullet points for lists.
8. Remind the user that rates and charges change.
9. Keep conditions and exceptions exactly; never turn "some" into "all".
10. Do not draw conclusions the passages do not state.

## Tests

`tests/test_chatbot_controller.py` replaces retrieval, the model and the location search with fakes and checks
each path above, including: grounded answer with the right source, prompt content, no-result fallback without
calling the model, model "no information" reply, empty model output, model down, knowledge base missing,
invented figure flagged, figure from context not flagged, rate notice, unsafe questions never reaching retrieval,
location answers built from records, location not found and database missing, the context size limit, and the
reply contract on every path. `scripts/evaluate.py` runs the 21-question set end to end with the real model.
