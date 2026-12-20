"""Append ONLY new sources from data/source_register.csv into data/processed/chunks.json
without overwriting the 225 existing OCR-enhanced chunks, then re-index ChromaDB.

Run from the project root:
    .\\.venv\\Scripts\\python.exe scripts\\add_new_sources.py
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from Controller.chatbot_controller import clear_cache  # noqa: E402
from Model.document_processor import chunk_source  # noqa: E402
from Model.source_register import download_sources, load_register  # noqa: E402
from Model.vector_store import build_index  # noqa: E402


def _norm_url(url: str) -> str:
    return (url or "").strip().rstrip("/").lower()


if __name__ == "__main__":
    print("1/4 Downloading any missing source files from source_register.csv ...")
    for sid, status in download_sources().items():
        if "already" not in str(status).lower():
            print(f"    {sid:8} {status}")

    print("2/4 Loading existing chunks (preserving all OCR chunks) ...")
    if config.CHUNKS_FILE.exists():
        data = json.loads(config.CHUNKS_FILE.read_text(encoding="utf-8"))
        existing = data["chunks"] if isinstance(data, dict) else data
    else:
        existing = []
    existing_urls = {_norm_url(c.get("url", "")) for c in existing if c.get("url")}
    existing_ids = {c["chunk_id"] for c in existing}
    print(f"    kept {len(existing)} existing chunks.")

    print("3/4 Extracting & appending ONLY new URLs not yet in chunks.json ...")
    report = {}
    added = []
    for src in load_register():
        if _norm_url(src.url) in existing_urls:
            continue
        new_chunks = chunk_source(src, report)
        for ch in new_chunks:
            if ch["chunk_id"] not in existing_ids:
                existing_ids.add(ch["chunk_id"])
                added.append(ch)
        info = report.get(src.source_id, {})
        print(f"    {src.source_id:8} {info.get('status', 'skipped'):<20} +{len(new_chunks)} chunks")

    combined = existing + added
    config.CHUNKS_FILE.write_text(
        json.dumps(
            {
                "built_on": str(date.today()),
                "schema_version": "1.0",
                "chunk_count": len(combined),
                "chunks": combined,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"    saved {len(combined)} total chunks (+{len(added)} new).")

    print("4/4 Re-indexing ChromaDB & clearing reply cache ...")
    count = build_index(combined)
    clear_cache()
    print(f"    DONE! Indexed {count} chunks into ChromaDB.")