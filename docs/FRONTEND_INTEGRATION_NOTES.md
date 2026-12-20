# Frontend ↔ Backend Integration Notes

**Owner:** Member 6 (Phase 7 — Streamlit Frontend & Chat UI)
**Counterpart:** Member 5 (Phase 6 — RAG Backend & Answer Rules)
**Last updated:** Phase 7 delivery

This is the handoff document required by the brief ("Frontend integration
notes"). It defines exactly what the UI needs, what it accepts, and what it does
when things go wrong.

---

## 1. Single entry point

The UI calls exactly one function, through `services/backend_client.ask()`:

```
            question (str)
                 │
                 ▼
    services.backend_client.ask()
                 │  ← input validation, discovery, timeout, normalisation
                 ▼
   Member 5: answer_question(question)  →  dict
                 │
                 ▼
    BackendResponse(answer, sources, status, message, latency_ms, engine)
                 │
                 ▼
         ui.components.render_*
```

The UI contains **no retrieval, prompting or model code** (brief requirement).
`services/backend_client.py` is the only file that knows Member 5 exists.

---

## 2. Preferred contract

```python
# backend/chatbot.py  (Member 5)
def answer_question(question: str) -> dict:
    ...
```

Return value:

| Key | Type | Required | Notes |
| --- | --- | --- | --- |
| `answer` | `str` | yes | Markdown allowed. Empty ⇒ treated as `no_answer`. |
| `sources` | `list[dict]` | recommended | See source shape below. |
| `status` | `"ok" \| "no_answer" \| "error"` | optional | Inferred if omitted. |
| `message` | `str` | optional | Small note shown under the answer / in the state block. |

Source item:

| Key | Type | Notes |
| --- | --- | --- |
| `title` | `str` | File/document name (required in practice) |
| `page` | `int \| str \| None` | Page number if available |
| `category` | `str` | e.g. `deposit`, `loan` |
| `score` | `float` | 0–1 relevance; shown as a percentage |
| `url` | `str` | Optional official link |
| `snippet` | `str` | Optional short excerpt (truncated to ~220 chars) |

Accepted aliases for the answer key: `answer`, `response`, `reply`, `text`,
`output`, `result`. For sources: `sources`, `citations`, `references`,
`documents`, `contexts`. This tolerance is intentional so a rough first version
from Member 5 works immediately.

### Other accepted shapes

```python
return "Plain answer"                       # string
return ("Answer", ["doc.pdf"])              # (answer, sources)
return {"answer": "...", "sources": [...]}  # preferred
```

Objects/dataclasses with `.answer` / `.sources` attributes also work (useful if
Member 5 wraps a result class). For LangChain-style documents, `.page_content`
and `.metadata["page"]` are read.

### Function signature rules

* The UI passes the question **positionally** when the signature allows it, else
  as `question=...`.
* Extra parameters must have **defaults** (e.g. `top_k: int = 4`).
* Required extras (e.g. `customer_id`) raise a clear UI error instead of
  silently failing.
* The function must be safe to call repeatedly; the UI calls it once per message.

---

## 3. Discovery order

Without configuration, the adapter imports the first module that exists and has
a callable in the list below:

**Modules:** `backend.chatbot`, `backend.rag`, `backend.rag_backend`,
`chatbot_backend`, `rag_backend`, `chatbot`

**Functions:** `answer_question`, `ask_question`, `get_answer`, `ask`, `chat`,
`generate_answer`

Override with environment variables (no code change):

```powershell
$env:SONALI_BACKEND_MODULE="backend.chatbot"
$env:SONALI_BACKEND_FUNCTION="answer_question"
```

If Member 5's module changes location later, update `config.py`
(`BACKEND_MODULE_CANDIDATES`) in a single PR.

---

## 4. Status and UI states

| Backend result | UI behaviour |
| --- | --- |
| `status="ok"` + answer + sources | Answer, **📚 Sources** expander, engine/latency/time meta |
| `status="ok"`, no sources | Answer + "No source references were returned" caption |
| `status="no_answer"` / empty answer | Neutral block: "I couldn't answer that from the approved documents", backend message, topic hint |
| `status="error"` / exception | Red error block with the message and a **Try again** button |
| Timeout (>90 s) | Error block: backend did not respond; model may still be loading |
| Empty/oversized input | Rejected before reaching the backend (toast), max 1000 chars |
| Backend module missing | Sidebar shows "Demo mode" (default) or "Backend not connected" when `SONALI_DEMO_MODE=0` |

The backend must **never** raise for a normal "nothing found" case — return
`no_answer` so the user gets guidance instead of a failure.

---

## 5. Configuration reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `SONALI_BACKEND_MODULE` | auto | Force backend module path |
| `SONALI_BACKEND_FUNCTION` | auto | Force backend function name |
| `SONALI_DEMO_MODE` | `1` | Use demo backend when the real one is missing |
| `SONALI_BACKEND_TIMEOUT` | `90` | Seconds before the call is abandoned |
| `SONALI_SHOW_DEV_DETAILS` | `0` | Reserved for verbose debugging |

Branding, copy and sample questions are in `config.py` — no UI strings are
hard-coded in `app.py`.

---

## 6. What the UI guarantees to Member 5

* The backend is called **once per user message**, with a trimmed non-empty
  string no longer than 1000 characters.
* Exceptions and timeouts are caught; the app never shows a Streamlit traceback
  to the user.
* Returned markdown is rendered as markdown; raw HTML in titles/snippets is
  escaped by the UI.
* Sources are capped at 5 displayed per answer (the rest are summarised).
* Session history lives in `st.session_state["messages"]`; each assistant
  message stores `answer`, `sources`, `status`, `message`, `engine`,
  `latency_ms`, `question`, `feedback`, `ts`.

---

## 7. Integration checklist (Member 5 → Member 6)

- [ ] `answer_question(question: str)` exists at one of the discovery paths.
- [ ] Returns the dict contract above (or a plain string).
- [ ] `sources` carry `title` and, where possible, `page` and `category`.
- [ ] Unsupported questions return `status="no_answer"` with a helpful `message`.
- [ ] `status="error"` only for genuine failures.
- [ ] Extra parameters have defaults; no required second argument.
- [ ] No Streamlit imports inside the backend (keeps it callable from tests).
- [ ] Smoke test from the repo root:

```powershell
python -c "from services.backend_client import ask; r = ask('What is a fixed deposit?'); print(r.status, r.engine, r.answer[:120], r.sources)"
```

Expected: `ok`, engine = Member 5's module path, non-empty answer, at least one
source for a grounded question.

---

## 8. Known limitations of the frontend

* History is per browser session and is cleared when the tab closes (no
  database — the brief only requires session history).
* Feedback uses Streamlit's native thumbs widget and is stored in session state
  only; nothing is sent to a server.
* No authentication — the prototype intentionally has no login and no customer
  data access.
* Streaming token output is not implemented; answers appear when the backend
  call completes. If Member 5 later adds a streaming generator, the adapter can
  be extended with `st.write_stream` without changing the page layout.
* The demo backend is a placeholder and must not be used for real policy
  answers.

---

## 9. How the app is served (development machine)

Streamlit listens on `http://127.0.0.1:8501` (IPv4 binding avoids a Windows
IPv6 accept error). Because the project sits under `htdocs`, `index.php` is a
wrapper so the friendly XAMPP address works too:

```
http://localhost/Ananna php/      →  index.php  →  iframe →  http://127.0.0.1:8501
```

`index.php` probes port 8501 with `fsockopen()` on every request:

* **Port open** — renders the app in a full-screen iframe.
* **Port closed** — renders a card explaining how to start `run_app.ps1`, with a
  **Try again** button.

Apache serves only this wrapper; no Python code runs through PHP. If Streamlit
is moved to another port, update `$port` and `$streamlitUrl` at the top of
`index.php`.
