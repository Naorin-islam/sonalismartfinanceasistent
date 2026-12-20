# Sonali Bank AI Chatbot (Merged Project)

An informational RAG chatbot for **Sonali Bank PLC** that answers customer questions about **deposits, loans, and banking services** from approved public documents, and searches **1,231 branches and 237 ATMs** from the official SQLite location database.

> **Disclaimer:** Academic/internship prototype. It is not an official Sonali Bank service, does not connect to core banking or customer accounts, and never asks for PINs, passwords, or OTPs.

## Project Structure

- `app.py`, `ui/`, `services/` — Streamlit chat interface & backend adapter (Phase 7)
- `backend/chatbot.py` — Unified bridge connecting the Streamlit UI to the RAG controller
- `Controller/` — Safety guardrails, query router, prompt builder, and RAG orchestration (Phase 6)
- `Model/` — Ollama LLM client (`llm.py`), ChromaDB vector store (`vector_store.py`), SQLite location search (`location_db.py`), document processor, and source register (Phases 2–5 & 8)
- `data/` — Official bank HTML/PDF documents, 225 OCR-enhanced chunks (`chunks.json`), and branch/ATM CSVs
- `storage/locations.db` — Pre-built SQLite database with 1,231 branches and 237 ATMs
- `scripts/` — Knowledge base builder, location DB builder, and evaluation scripts
- `tests/` — Unit and integration test suites

## Quick Start (Windows)

1. **Install Python 3.10–3.12** (check *"Add Python to PATH"*).
2. **Install Ollama** from [ollama.com/download](https://ollama.com/download) and keep it running, then pull the model:
   ```powershell
   ollama pull qwen2.5:7b
   ```
   *(On PCs with less than 16 GB RAM, use `ollama pull qwen2.5:3b` and set `$env:LLM_MODEL="qwen2.5:3b"` before running.)*
3. **Run `setup.bat`** (double-click once) to create `.venv`, install packages, and build the ChromaDB knowledge base.
4. **Run `run.bat`** (or `streamlit run app.py`) to open the chatbot at <http://localhost:8501>.

## Manual Setup (PowerShell / Terminal)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\build_knowledge_base.py
streamlit run app.py
```

## Running Tests

```powershell
python -m pytest -q tests
```
