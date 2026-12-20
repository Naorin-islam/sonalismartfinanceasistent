"""Phase 8: build storage/locations.db from data/locations/*.csv.  Run: python scripts/build_locations.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Model.location_db import build_database  # noqa: E402

if __name__ == "__main__":
    print("Imported:", build_database())
