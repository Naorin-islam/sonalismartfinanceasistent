# Handoff: how the team uses Member 2's outputs

| Member | Role | Uses |
|---|---|---|
| [Member 1](#member-1--integration) | Project integration | setup, dependencies, file locations, schema, shared-file decisions |
| [Member 3](#member-3--embeddings-and-chromadb) | Embeddings and ChromaDB | `data/processed/processed_chunks.json` via `src/chunk_loader.py` |
| [Member 5](#member-5--rag-backend) | RAG backend | `src/location_service.py` (branch/ATM search) and the chunk metadata rules |

Setup and run commands are in [README.md](README.md). The examples below are
real outputs from the current data.

---

## Member 3 — Embeddings and ChromaDB

### The file

`member2/data/processed/processed_chunks.json` (UTF-8):

```json
{
  "schema_version": "1.0",
  "chunk_count": 225,
  "chunks": [
    {
      "chunk_id": "SB-LOAN-001_p001_c001",
      "text": "Personal Loan • Sonali Bank PLC\nPersonal Loan\nFlexible personal loans for any legitimate purpose ...",
      "metadata": {
        "source_id": "SB-LOAN-001",
        "source_name": "Personal Loan",
        "category": "loan",
        "page_number": 1,
        "source_url": "https://www.sonalibank.com.bd/loan-and-advances/personal-loan.php",
        "source_type": "html",
        "file_name": "SB-LOAN-001_personal_loan.html",
        "section": "",
        "language": "en",
        "extraction_quality": "ok",
        "collection_date": "2026-12-14",
        "char_count": 564
      }
    }
  ]
}
```

| Field | Guaranteed | Notes |
|---|---|---|
| `chunk_id` | yes | `<source_id>_p<page>_c<n>`, unique |
| `text` | yes | non-empty; starts with the section path when it has one |
| `metadata.source_id`, `source_name`, `source_url` | yes | for citing the source |
| `metadata.category` | yes | `deposit`, `loan` or `service` |
| `metadata.page_number` | yes | 1-based (HTML pages: 1) |
| `metadata.extraction_quality` | yes | `ok`, `ocr`, `ocr_unclear_values`, `degraded_bangla_glyphs` |
| `metadata.language` | yes | `bn`, `en` or `mixed` (choose a multilingual embedding model: 138 chunks are Bangla, 86 English, 1 mixed) |
| `metadata.section` | yes | heading path, `""` if none |
| other metadata | yes | `source_type`, `file_name`, `collection_date`, `char_count` |

Every metadata value is a string or integer, as ChromaDB requires. Field
names won't change while `schema_version` is `"1.0"`.

### Loading it

`src/chunk_loader.py` reads the file, checks every chunk, and returns the
three lists `collection.add()` / `upsert()` take:

```python
import sys
sys.path.insert(0, "member2")          # path of the member2 folder

from src.chunk_loader import load_chunks, to_chroma_records

chunks = load_chunks()                 # or load_chunks("path/to/processed_chunks.json")
ids, documents, metadatas = to_chroma_records(chunks)
```

`load_chunks` raises `ChunkFileError` with a clear message if the file is
missing, malformed or has duplicate IDs. `load_chunks(categories={"loan"})`
filters by category. To check the file from PowerShell:

```powershell
.\.venv\Scripts\python.exe -m src.chunk_loader
```

### Example: storing in ChromaDB

A sketch for Member 3's own module. ChromaDB is not a Member 2 dependency,
so this snippet hasn't been run here. Pick the embedding function you use
for the project.

```python
import chromadb

client = chromadb.PersistentClient(path="chroma_db")
# Chunk IDs depend on position, so rebuild the collection whenever
# processed_chunks.json is regenerated (stale IDs would otherwise remain).
try:
    client.delete_collection("sonali_bank_docs")
except Exception:  # not created yet; the exception type depends on the ChromaDB version
    pass
collection = client.create_collection("sonali_bank_docs",
                                      metadata={"hnsw:space": "cosine"})
collection.add(ids=ids, documents=documents, metadatas=metadatas)

hits = collection.query(query_texts=["personal loan tenure"], n_results=5,
                        where={"category": "loan"})
```

---

## Member 5 — RAG backend

### Rules for answers built from the chunks

1. **Cite the source.** Every answer should name `source_name` and give
   `source_url` from the chunk metadata.
2. **`[unclear in scan]` means unknown.** OCR could not read that value
   reliably. Say it is not available and point to the official document. Never
   let the model fill it in. (17 chunks; `extraction_quality ==
   "ocr_unclear_values"`.)
3. **OCR text (`ocr`, `ocr_unclear_values`) can contain spelling errors.**
   For figures from these chunks, add "please confirm with the branch or the
   official document".
4. **Old vs new rates.** `intt_rates.pdf` (SB-DEP-002) contains several rate
   circulars, from 2024 to 2026. Each chunk's text starts with its circular,
   e.g. `প্রধান কার্যালয় পরিপত্র নম্বর-১৮ ... (কার্যকর: ১৬ জুন, ২০২৬)`. For
   "current rate" questions, use the newest circular that covers the product,
   and say which circular and date the rate comes from.
5. **Unavailable topics.** The official ATM-services and Islamic-banking pages
   had no content when collected, so the chatbot has no data on them. It
   should say so rather than answer from the model's general knowledge.

### Location search API

```python
import sys
sys.path.insert(0, "member2")

from src.location_service import (
    search_branches, search_atms, search_locations,
    search_by_district, search_by_address, get_branch_by_routing_number,
)
```

| Function | Purpose |
|---|---|
| `search_locations(query, district=None, limit=5, db_path=None)` | **Free-text chatbot questions.** Branches and ATMs together |
| `search_branches(query=None, district=None, division=None, limit=10, db_path=None)` | Branches by name, area, address, district, division |
| `search_atms(query=None, district=None, division=None, limit=10, db_path=None)` | ATMs by name, related branch, area, district, division |
| `search_by_district(district, kind="branches", limit=10, db_path=None)` | All branches (`kind="branches"`) or ATMs (`kind="atms"`) in a district |
| `search_by_address(text, kind="branches", limit=10, db_path=None)` | Match the address only |
| `get_branch_by_routing_number(routing_number, db_path=None)` | Exact 9-digit routing number |

Behaviour:
* Matching is case-insensitive at word starts: "rail" finds "Rail Road", not
  "Narail".
* Filler words ("where", "branch", "atm", "near", "sonali", ...) are ignored,
  so the raw user question can be passed in.
* Old district/division spellings work (Chittagong, Comilla, Barisal,
  "-gonj").
* All SQL is parameterized.
* The database is opened read-only.
* `db_path` defaults to `member2/data/locations/sonali_locations.db`.
  Override it with the `SONALI_LOCATIONS_DB` environment variable.

### Response format

Every function returns a dict and never raises for bad input:

```json
{
  "status": "ok",
  "message": "Found 1 Sonali Bank branch matching 'rail road'.",
  "query": {"query": "rail road", "district": null, "division": null, "limit": 10},
  "count": 1,
  "total_matches": 1,
  "results": [
    {
      "type": "branch",
      "branch_name": "BAGERHAT BRANCH",
      "branch_code": "29017",
      "district": "Bagerhat",
      "division": "Khulna",
      "address": "Rail Road, Bagerhat",
      "routing_number": "200010074",
      "phone": "Mobile: 01755530671; Phone: 02477751707",
      "source_url": "https://www.sonalibank.com.bd/inland_branch.php",
      "verified": true
    }
  ]
}
```

| `status` | Meaning | What the chatbot should do |
|---|---|---|
| `ok` | results found | show `results` (`count` shown out of `total_matches`) |
| `not_found` | nothing matched, or unknown district/division | show `message`; suggest another spelling or the district |
| `invalid_input` | empty query, wrong type, too long, bad `limit` (1–100) | ask the user to rephrase |
| `error` | database missing or unreadable | "location search is unavailable"; log `message` |

ATM results have `type: "atm"`, `atm_name`, `atm_code`, `related_branch`,
`latitude`, `longitude` and `map_url` (Google Maps link, or `null` when the
site gave no coordinates). `address` is `null` for most ATMs because the
official ATM page doesn't publish addresses; use `related_branch` and
`map_url` instead.

`search_locations` returns `branches` and `atms` lists instead of `results`:

```json
{"status": "ok", "message": "Found 14 branch(es) and 3 ATM(s).",
 "query": {"query": "bagerhat", "district": null, "limit": 1}, "count": 2,
 "branches": [{"type": "branch", "branch_name": "BAGERHAT BRANCH", "...": "..."}],
 "atms": [{"type": "atm", "atm_name": "BAGERHAT BRANCH, BAGERAT ATM",
           "map_url": "https://www.google.com/maps?q=22.657234,89.79538", "...": "..."}]}
```

Phone numbers are published branch contact numbers. Branch hours, services
or other details aren't in the database, so the chatbot must not invent them.

---

## Member 1 — Integration

### Install

Python 3.11+.

```powershell
.\.venv\Scripts\pip.exe install -r member2\requirements.txt
```

| Package | Needed for |
|---|---|
| `pypdf>=5.0.0` | PDF text extraction (Phase 3) |
| `requests>=2.31.0` | downloading sources and location lists |
| `pytest>=8.0.0` | tests |
| `pytesseract>=0.3.10`, `pypdfium2>=4.0.0` | optional: OCR of new scanned PDFs (also needs the Tesseract program, see OCR_SETUP.md) |

The chatbot at runtime needs **none** of these. `location_service.py`,
`database.py` and `chunk_loader.py` use only the standard library (`sqlite3`,
`json`, `re`).

### Files other modules read

| File | Read by | Produced by |
|---|---|---|
| `member2/data/processed/processed_chunks.json` | Member 3 | `scripts/process_pdfs.py` |
| `member2/data/locations/sonali_locations.db` | Member 5 (via `location_service.py`) | `scripts/import_locations.py` |
| `member2/data/processed/source_register.csv` | anyone citing sources | Phase 2 (hand-curated) |

### Database schema (`sonali_locations.db`)

```sql
CREATE TABLE branches (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_code     TEXT,                 -- unique when present
    branch_name     TEXT NOT NULL,
    district        TEXT NOT NULL,        -- canonical name (64 districts)
    division        TEXT NOT NULL,        -- canonical name (8 divisions)
    address         TEXT NOT NULL,
    routing_number  TEXT,                 -- 9 digits, nullable
    phone           TEXT,                 -- nullable
    source_url      TEXT NOT NULL,
    verified        INTEGER NOT NULL DEFAULT 0,   -- 1 = copied from the official site
    collected_on    TEXT                  -- YYYY-MM-DD
);
CREATE TABLE atms (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    atm_code        TEXT,                 -- unique when present
    atm_name        TEXT NOT NULL,
    district        TEXT NOT NULL,
    division        TEXT NOT NULL,
    address         TEXT,                 -- nullable: the official ATM list has no addresses
    related_branch  TEXT,
    latitude        REAL,
    longitude       REAL,
    source_url      TEXT NOT NULL,
    verified        INTEGER NOT NULL DEFAULT 0,
    collected_on    TEXT
);
-- Also unique on (lower(name), lower(district)); indexes on district, division, routing_number.
```

This matches the fields the project brief asked for, plus `branch_code`,
`atm_code`, `related_branch`, coordinates and `collected_on` for traceability.
`atms.address` is nullable because the source has no ATM addresses.

### Modules

| Module | Public functions |
|---|---|
| `src/location_service.py` | the six search functions above |
| `src/chunk_loader.py` | `load_chunks`, `to_chroma_records`, `validate_chunk` |
| `src/database.py` | `get_connection(db_path, read_only=False)`, `create_tables`, `initialize_database`, `table_counts` |
| `src/pdf_processor.py` | `extract_pdf(path, ocr_page=None)`, `extract_html(path)`, `extract_document(path, source_type)` |
| `src/chunker.py` | `ChunkConfig(chunk_size, chunk_overlap, min_chunk_size)`, `chunk_blocks` |
| `src/text_cleaner.py` | `normalize_text`, `clean_page_text`, `remove_repeated_headers_footers`, ... |
| `src/ocr_processor.py` | `ocr_pdf_page`, `ocr_available`, `decide_cell`, `finalize_page` |
| `src/bd_geography.py` | `canonical_district`, `canonical_division`, `division_of` |

Every function has a docstring with arguments, return values and errors.

### Decisions needed from Member 1

1. **Package name `src`.** Member 2's code imports `src.<module>` with
   `member2/` on `sys.path`. If another member also has a top-level `src`
   package, the two will clash. Options:
   * keep `member2/` separate and add it to `sys.path` only where needed (as
     in the examples above), or
   * rename `member2/src` to `member2/member2_data` (a search-and-replace of
     `src.` imports; tests confirm it).

   Please say which before the merge.
2. **Shared `requirements.txt`.** Merge the 3 runtime/test lines above. The 2
   OCR packages are optional: they can stay only in `member2/requirements.txt`.
3. **Large files in Git.** The official source files (`data/raw/`, 24 MB) are
   committed so the chunks can be rebuilt exactly. If the team prefers a
   smaller repository, they can be removed (`collect_sources.py` downloads them
   again), but the website may change by then. Tesseract language data
   (`tessdata/`, 25 MB) is not committed (`.gitignore`).
4. **Paths.** All paths are relative to the `member2` folder, so it works from
   any working directory. Only `location_service` has a path override
   (`SONALI_LOCATIONS_DB`).
