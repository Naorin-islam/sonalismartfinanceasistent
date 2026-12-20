"""Build the ChromaDB knowledge base.

By default, indexes the pre-processed chunks in `data/processed/chunks.json`
(which includes OCR-extracted rate & charge circulars).
Pass `--rebuild` to re-download sources and re-chunk from `data/raw/`.

Run from the project root:
    python scripts/build_knowledge_base.py
    python scripts/build_knowledge_base.py --rebuild
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from Model.document_processor import build_chunks  # noqa: E402
from Model.source_register import download_sources  # noqa: E402
from Model.vector_store import build_index  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build ChromaDB index for Sonali Bank RAG")
    parser.add_argument("--rebuild", action="store_true", help="Re-download & re-chunk raw files")
    args = parser.parse_args()

    if args.rebuild or not config.CHUNKS_FILE.exists():
        print("1/3 Checking source documents ...")
        for source_id, status in download_sources().items():
            print(f"    {source_id:8} {status}")
        print("2/3 Extracting and chunking ...")
        chunks, report = build_chunks()
        for source_id, info in report.items():
            print(f"    {source_id:8} {info['status']:<20} chunks: {info.get('chunks', 0)}")
    else:
        print(f"1/2 Loading pre-processed chunks from {config.CHUNKS_FILE.name} ...")
        payload = json.loads(config.CHUNKS_FILE.read_text(encoding="utf-8"))
        chunks = payload["chunks"] if isinstance(payload, dict) else payload

    print(f"    total chunks: {len(chunks)}")
    print("Building the ChromaDB index (first run downloads the embedding model) ...")
    print(f"    indexed {build_index(chunks)} chunks. Done.")

    # Clear cached replies so answers always reflect the newly indexed knowledge base.
    from Controller.chatbot_controller import clear_cache
    clear_cache()
    print("Cleared cached replies (storage/reply_cache.json).")