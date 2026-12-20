"""Phase 2: the source register (one row per official document) and the downloader."""
import csv
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import config

OFFICIAL_DOMAIN = "https://www.sonalibank.com.bd/"
CATEGORIES = ("deposit", "loan", "service")


@dataclass
class Source:
    source_id: str
    title: str
    category: str
    source_type: str
    url: str
    file_name: str
    notes: str = ""

    @property
    def path(self) -> Path:
        return config.RAW_DIR / self.file_name


def load_register(path=None) -> list[Source]:
    """Read and validate the register. Only official sonalibank.com.bd links are accepted."""
    sources, seen = [], set()
    with open(path or config.SOURCE_REGISTER, encoding="utf-8-sig", newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            src = Source(**{k: (row.get(k) or "").strip() for k in Source.__dataclass_fields__})
            if not src.url.startswith(OFFICIAL_DOMAIN):
                raise ValueError(f"Line {line}: {src.url} is not an official Sonali Bank link")
            if src.category not in CATEGORIES:
                raise ValueError(f"Line {line}: unknown category '{src.category}'")
            if src.source_type not in ("html", "pdf"):
                raise ValueError(f"Line {line}: source_type must be html or pdf")
            if src.source_id in seen:
                raise ValueError(f"Line {line}: duplicate source_id {src.source_id}")
            seen.add(src.source_id)
            sources.append(src)
    return sources


def download_sources(sources=None, skip_existing=True, delay=1.0) -> dict:
    """Download every registered document into data/raw/. Returns a status per source."""
    import requests

    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    status = {}
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 (internship research prototype)"
    for src in sources or load_register():
        if skip_existing and src.path.exists() and src.path.stat().st_size > 0:
            status[src.source_id] = "already downloaded"
            continue
        try:
            response = session.get(src.url, timeout=60)
            response.raise_for_status()
            src.path.write_bytes(response.content)
            status[src.source_id] = f"downloaded {len(response.content):,} bytes on {date.today()}"
        except Exception as error:  # network problems must not stop the other downloads
            status[src.source_id] = f"failed: {error}"
        time.sleep(delay)
    return status
