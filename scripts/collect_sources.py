"""Phase 2: download the official documents listed in data/source_register.csv.

Run from the project folder:  python scripts/collect_sources.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Model.source_register import download_sources  # noqa: E402

if __name__ == "__main__":
    for source_id, status in download_sources(skip_existing="--force" not in sys.argv).items():
        print(f"{source_id:8} {status}")
