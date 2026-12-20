"""Phase 3: extract text from the downloaded HTML pages and PDFs, clean it and split it into chunks.

Every chunk keeps its source (id, title, url, category), its section heading and page number,
so the chatbot can always show where an answer came from.
"""
import json
import re
from datetime import date

import config
from Model.source_register import Source, load_register

BLOCK_TAGS = ["p", "li", "tr", "div", "section", "article", "br", "ul", "ol", "table", "dt", "dd"]
CELL_TAGS = ["td", "th"]
HEADING_TAGS = ["h1", "h2", "h3", "h4", "h5"]
DROP_TAGS = ["script", "style", "nav", "header", "footer", "noscript", "form", "svg", "iframe"]
# Menu / link text that appears on many pages and carries no information
BOILERPLATE = re.compile(r"^(home|menu|login|search|read more|download.*form|check eligibility|apply now|"
                         r"back to top|copyright.*|all rights reserved.*|share|print)$", re.I)
ENGLISH_STOPWORDS = set("""a an the and or of to in for on by with from at as is are be been was were will shall
may can must not no this that these those it its which who any all each per than other such into under up""".split())
MARK = "§HEADING§"


# ----------------------------------------------------------------------------- HTML
def extract_html(raw: bytes) -> list[dict]:
    """Return [{'section': heading, 'text': text}] in page order."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(DROP_TAGS):
        tag.decompose()
    for button in soup.find_all("button"):  # buttons are noise, except accordion titles inside headings
        if not button.find_parent(HEADING_TAGS):
            button.decompose()
    for tag in soup.find_all(HEADING_TAGS):
        tag.string = " ".join(tag.get_text(" ").split())  # a heading is always one line
        tag.insert_before(f"\n{MARK} ")
        tag.insert_after("\n")
    for tag in soup.find_all(CELL_TAGS):  # keep a table row on one line: "Benapole Br | 7 days"
        tag.insert_after(" | ")
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    body = soup.body or soup
    lines = [re.sub(r"\s+", " ", line).strip().strip("|").strip() for line in body.get_text(" ").split("\n")]

    blocks, section, buffer = [], "", []
    for line in lines:
        if not line or BOILERPLATE.match(line):
            continue
        if line.startswith(MARK):
            heading = line.replace(MARK, "").strip()
            if heading:
                if buffer:
                    blocks.append({"section": section, "text": "\n".join(buffer)})
                    buffer = []
                section = heading
            continue
        if not buffer or buffer[-1] != line:  # drop immediate repeats
            buffer.append(line)
    if buffer:
        blocks.append({"section": section, "text": "\n".join(buffer)})
    return blocks


# ----------------------------------------------------------------------------- PDF
def text_quality(text: str) -> str:
    """'ok' for readable English, 'bangla' for Bangla Unicode, 'unreadable' for legacy-font or empty text."""
    words = re.findall(r"[A-Za-z]+", text)
    bangla = len(re.findall(r"[ঀ-৿]", text))
    if bangla > len("".join(words)):
        return "bangla"
    if len(words) < 15:
        return "unreadable"
    stop_ratio = sum(w.lower() in ENGLISH_STOPWORDS for w in words) / len(words)
    return "ok" if stop_ratio >= 0.10 else "unreadable"


def extract_pdf(path) -> list[dict]:
    """Return [{'page': n, 'text': text, 'quality': ...}] for every page."""
    from pypdf import PdfReader

    pages = []
    for number, page in enumerate(PdfReader(str(path)).pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # a broken page must not stop the whole document
            text = ""
        text = "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines() if ln.strip())
        pages.append({"page": number, "text": text, "quality": text_quality(text)})
    return pages


# ----------------------------------------------------------------------------- chunking
def split_words(text: str, size: int, overlap: int) -> list[str]:
    """Split text into pieces of at most `size` words (keeping line breaks), repeating about
    `overlap` words between pieces so a fact cut at the edge still appears whole in one piece."""
    lines = [ln.split() for ln in text.split("\n") if ln.strip()]
    if sum(len(ln) for ln in lines) <= size:
        return [text]
    # Long lines (paragraphs, PDF pages) are cut into short pieces so the overlap can be carried over
    cut = max(5, overlap)
    flat = []
    for ln in lines:
        flat += [ln[i:i + cut] for i in range(0, len(ln), cut)] if len(ln) > cut else [ln]
    pieces, current = [], []
    for ln in flat:
        if current and sum(len(x) for x in current) + len(ln) > size:
            pieces.append("\n".join(" ".join(x) for x in current))
            keep, count = [], 0
            for prev in reversed(current):  # carry the last lines over as overlap
                if count + len(prev) > overlap:
                    break
                keep.insert(0, prev)
                count += len(prev)
            current = keep
        current.append(ln)
    if current:
        pieces.append("\n".join(" ".join(x) for x in current))
    return pieces


def _units(src: Source):
    """Readable text units of one source, plus pages that were skipped and why."""
    if src.source_type == "html":
        return [{"section": b["section"], "page": 1, "text": b["text"]}
                for b in extract_html(src.path.read_bytes())], {}
    pages = extract_pdf(src.path)
    units = [{"section": "", "page": p["page"], "text": p["text"]} for p in pages if p["quality"] != "unreadable"]
    skipped = {p["page"]: p["quality"] for p in pages if p["quality"] == "unreadable"}
    return units, skipped


def chunk_source(src: Source, report: dict) -> list[dict]:
    if not src.path.exists():
        report[src.source_id] = {"title": src.title, "status": "missing file (run scripts/collect_sources.py)"}
        return []
    units, skipped = _units(src)

    # Join small blocks (same page) until each group has enough words to stand on its own.
    groups = []
    for unit in units:
        named = unit["section"] and unit["section"] != src.title
        text = f"{unit['section']}: {unit['text']}" if named else unit["text"]
        last = groups[-1] if groups else None
        if last and last["page"] == unit["page"] and len(last["text"].split()) < 60:
            last["text"] += "\n" + text
            if named and unit["section"] not in last["sections"]:
                last["sections"].append(unit["section"])
        else:
            groups.append({"page": unit["page"], "text": text, "sections": [unit["section"]] if named else []})

    chunks = []
    for group in groups:
        section = " / ".join(group["sections"][:3])
        heading = f"{src.title} > {section}" if section else src.title
        for piece in split_words(group["text"], config.CHUNK_SIZE_WORDS, config.CHUNK_OVERLAP_WORDS):
            if len(piece.split()) < config.MIN_CHUNK_WORDS:
                continue
            chunks.append({
                "chunk_id": f"{src.source_id}_p{group['page']:02d}_c{len(chunks) + 1:03d}",
                "text": f"{heading}\n{piece}",
                "source_id": src.source_id,
                "title": src.title,
                "category": src.category,
                "section": section,
                "page": group["page"],
                "url": src.url,
                "language": "bn" if text_quality(piece) == "bangla" else "en",
            })
    report[src.source_id] = {
        "title": src.title,
        "type": src.source_type,
        "chunks": len(chunks),
        "pages_not_indexed": skipped,
        "status": "processed" if chunks else "no readable text (scanned or legacy-font PDF; needs OCR)",
    }
    return chunks


def build_chunks(sources=None) -> tuple[list[dict], dict]:
    """Process every registered source, write data/processed/chunks.json and the report."""
    report, chunks = {}, []
    for src in sources or load_register():
        chunks.extend(chunk_source(src, report))
    config.CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CHUNKS_FILE.write_text(json.dumps(
        {"built_on": str(date.today()), "chunk_count": len(chunks), "chunks": chunks},
        ensure_ascii=False, indent=1), encoding="utf-8")
    config.INGEST_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return chunks, report


def load_chunks(path=None) -> list[dict]:
    data = json.loads((path or config.CHUNKS_FILE).read_text(encoding="utf-8"))
    ids = [c["chunk_id"] for c in data["chunks"]]
    if len(ids) != len(set(ids)):
        raise ValueError("chunks.json has duplicate chunk ids; rebuild it")
    return data["chunks"]
