# Phase 9 — UI Test Checklist (Member 6)

UI interaction, history, source display and error states, as required by the
shared Phase 9 section of the work-distribution guide.

Record the **Actual** and **Pass/Fail** columns while testing. Copy rows into a
GitHub Issue for any failure, with steps to reproduce.

Environment: Windows 11, Python 3.12, Streamlit (see `requirements.txt`),
backend = ☐ Member 5 module ☐ Demo backend.

| # | Test | Steps | Expected | Actual | P/F |
| --- | --- | --- | --- | --- | --- |
| UI-01 | App launch | `streamlit run app.py` | Page loads, hero + sidebar visible, no traceback | | |
| UI-02 | Backend indicator | Open sidebar | Green "Backend connected" (real) or amber "Demo mode" | | |
| UI-03 | Deposit answer | Click a 💰 Deposits sample question | Answer appears, user + assistant bubbles, latency shown | | |
| UI-04 | Loan answer | Type a loan question, press Enter | Assistant answer appears without page reload | | |
| UI-05 | Service answer | Ask a banking-services question | Answer appears; no unrelated content | | |
| UI-06 | Location answer | Ask "branch in Dhaka" | Location answer or matching branch records from Member 2 | | |
| UI-07 | Source display | Expand **📚 Sources** | Title, page/category, relevance where provided | | |
| UI-08 | Empty-state suggestions | Load with no history, click a suggestion row | Question is sent and answered immediately | | |
| UI-09 | History persists | Ask 3 questions, change sidebar expander | All messages remain in order | | |
| UI-10 | Clear chat | Click **New chat** | History empties, empty state returns, download button disappears | | |
| UI-11 | No-answer state | Ask "how do I bake sourdough bread?" | Neutral "couldn't answer" block + topic guidance, no red error | | |
| UI-12 | Error state | Ask `[demo:error]` (demo mode) | Red error block + **Try again**; retry re-asks the question | | |
| UI-13 | Empty submission | Try to send blank / spaces | Nothing is sent; toast if attempted via API | | |
| UI-14 | Long input | Paste >1000 characters and send | Validation message, no backend call | | |
| UI-15 | Out-of-scope | Ask "show my account balance" | Refusal explaining informational-only scope; no fabricated data | | |
| UI-16 | Ambiguous question | Ask "tell me about accounts" | Reasonable grounded answer or no-answer; no invention | | |
| UI-17 | Timeout protection | Temporarily set `SONALI_BACKEND_TIMEOUT=1` with a slow backend | Error block after ~1 s; UI stays usable | | |
| UI-18 | Backend disconnected | `SONALI_DEMO_MODE=0`, rename Member 5 module | Clear "backend not connected" error, sidebar red dot, app does not crash | | |
| UI-19 | Transcript export | Ask 2 questions → **Download transcript** | Markdown file contains both turns, sources and scope notice | | |
| UI-20 | Feedback buttons | Click 👍 then 👎 | Acknowledged in-session; no error | | |
| UI-21 | Narrow window | Resize to ~400 px wide | Cards stack, text readable, no horizontal scroll | | |
| UI-22 | Refresh (F5) | Reload the tab | App still runs; session history reset (documented limitation) | | |
| UI-23 | Integrated backend | With Member 5 module installed | Same behaviour, engine label shows their module, real sources shown | | |

## Demo-mode triggers (for testers)

| Trigger | Simulates |
| --- | --- |
| `[demo:error]` | Backend exception → UI error state + retry |
| `[demo:empty]` | Empty retrieval → UI no-answer state |
| Anything unrelated to the four topics | No-answer state |
| "balance", "transactions", "PIN", "OTP" | Out-of-scope refusal |

These only exist in `services/demo_backend.py` and have no effect once the real
backend is connected.

## Automatable checks (already covered)

`python -m unittest discover -s tests -v`

* normalisation of string / dict / tuple / object backend shapes
* timeout handling, exception handling, signature handling
* demo routing and four-topic coverage
* input validation

`tests/test_ui_app.py` runs the page with Streamlit's AppTest: launch, sidebar
samples, chat submission, source capture, clear chat and error/no-answer states.
