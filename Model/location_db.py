"""Phase 8: branch and ATM database (SQLite) and search.

search_locations(text) understands free-text questions such as "ATM in Gulshan" or
"Sonali Bank branch near Rail Road, Bagerhat" and returns a dict:
  {"status": "ok" | "not_found" | "invalid_input" | "error", "message": str,
   "kind": "branch" | "atm" | "any", "district": str | None, "branches": [...], "atms": [...]}
"""
import csv
import re
import sqlite3
from contextlib import closing

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_code TEXT, branch_name TEXT NOT NULL, district TEXT NOT NULL, division TEXT NOT NULL,
    address TEXT NOT NULL, routing_number TEXT, phone TEXT, source_url TEXT NOT NULL, collected_on TEXT);
CREATE TABLE IF NOT EXISTS atms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atm_code TEXT, atm_name TEXT NOT NULL, district TEXT NOT NULL, division TEXT NOT NULL,
    related_branch TEXT, latitude REAL, longitude REAL, source_url TEXT NOT NULL, collected_on TEXT);
CREATE INDEX IF NOT EXISTS ix_branch_district ON branches(district);
CREATE INDEX IF NOT EXISTS ix_atm_district ON atms(district);
"""

# Old or common spellings -> the official district names used in the data
DISTRICT_ALIASES = {
    "chittagong": "Chattogram", "ctg": "Chattogram", "comilla": "Cumilla", "barisal": "Barishal",
    "bogra": "Bogura", "jessore": "Jashore", "jhenaidah": "Jhenaidah", "chapai nawabganj": "Chapainawabganj",
    "netrokona": "Netrakona", "moulvibazar": "Moulvibazar", "maulvibazar": "Moulvibazar",
    "coxs bazar": "Cox's Bazar", "cox's bazar": "Cox's Bazar", "jhalakathi": "Jhalokati",
}
# Words that say nothing about the place
FILLER = set("""a an the in at on of near nearby nearest closest where wheres is are there any some me my i
we you please find show list tell give want need looking for to which what how can get sonali bank
bank's branch branches atm atms booth booths location locations address addresses office located
area city district road near by around""".split())

MAX_QUERY = 200


def _connect(db_path=None, read_only=False):
    path = str(db_path or config.LOCATIONS_DB)
    if read_only:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    return sqlite3.connect(path)


def build_database(db_path=None, branches_csv=None, atms_csv=None) -> dict:
    """(Re)create the database from the CSV files. Rows without a name, district or address are skipped."""
    path = db_path or config.LOCATIONS_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    counts = {"branches": 0, "atms": 0, "skipped": 0}
    with closing(_connect(path)) as con:
        con.executescript("DROP TABLE IF EXISTS branches; DROP TABLE IF EXISTS atms;" + SCHEMA)
        with open(branches_csv or config.BRANCHES_CSV, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if not (r["branch_name"].strip() and r["district"].strip() and r["address"].strip()):
                    counts["skipped"] += 1
                    continue
                con.execute("INSERT INTO branches (branch_code, branch_name, district, division, address, "
                            "routing_number, phone, source_url, collected_on) VALUES (?,?,?,?,?,?,?,?,?)",
                            [r[k].strip() for k in ("branch_code", "branch_name", "district", "division", "address",
                                                    "routing_number", "phone", "source_url", "collected_on")])
                counts["branches"] += 1
        with open(atms_csv or config.ATMS_CSV, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if not (r["atm_name"].strip() and r["district"].strip()):
                    counts["skipped"] += 1
                    continue
                lat = float(r["latitude"]) if r["latitude"].strip() else None
                lon = float(r["longitude"]) if r["longitude"].strip() else None
                con.execute("INSERT INTO atms (atm_code, atm_name, district, division, related_branch, latitude, "
                            "longitude, source_url, collected_on) VALUES (?,?,?,?,?,?,?,?,?)",
                            [r["atm_code"].strip(), r["atm_name"].strip(), r["district"].strip(), r["division"].strip(),
                             r["related_branch"].strip(), lat, lon, r["source_url"].strip(), r["collected_on"].strip()])
                counts["atms"] += 1
        con.commit()
    return counts


def _districts(con):
    rows = con.execute("SELECT DISTINCT district FROM branches UNION SELECT DISTINCT district FROM atms").fetchall()
    return {d.lower(): d for (d,) in rows}


def _find_district(text, known):
    """Return (district, text without the district name)."""
    lower = text.lower()
    names = list(DISTRICT_ALIASES.items()) + sorted(known.items(), key=lambda kv: len(kv[0]), reverse=True)
    for key, name in names:  # longest official names first: "Cox's Bazar" before "Bazar"
        pattern = rf"\b{re.escape(key)}\b"
        if re.search(pattern, lower):
            return name, re.sub(pattern, " ", lower)
    return None, lower


def _keywords(text):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return [w for w in words if w not in FILLER and len(w) > 1]


def _kind(text):
    lower = text.lower()
    wants_atm = bool(re.search(r"\b(atm|atms|booth|cash machine|withdraw)", lower))
    wants_branch = bool(re.search(r"\bbranch", lower))
    if wants_atm and not wants_branch:
        return "atm"
    if wants_branch and not wants_atm:
        return "branch"
    return "any"


def _word_clause(columns, words):
    """Every keyword must appear at a word start in one of the columns."""
    sql, params = [], []
    for w in words:
        parts = []
        for col in columns:
            parts.append(f"(' ' || lower({col}) LIKE ?)")
            params.append(f"% {w}%")
        sql.append("(" + " OR ".join(parts) + ")")
    return " AND ".join(sql), params


def _search(con, table, columns, district, words, limit):
    where, params = [], []
    if district:
        where.append("district = ?")
        params.append(district)
    if words:
        clause, p = _word_clause(columns, words)
        where.append(clause)
        params += p
    if not where:
        return 0, []
    sql = f"FROM {table} WHERE " + " AND ".join(where)
    total = con.execute(f"SELECT COUNT(*) {sql}", params).fetchone()[0]
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(f"SELECT * {sql} ORDER BY 2 LIMIT ?", params + [limit]).fetchall()]
    con.row_factory = None
    return total, rows


def search_locations(text, limit=5, db_path=None) -> dict:
    if not isinstance(text, str) or not text.strip():
        return {"status": "invalid_input", "message": "Please tell me a district, area or branch name."}
    if len(text) > MAX_QUERY:
        return {"status": "invalid_input", "message": "Please use a shorter location search."}
    try:
        with closing(_connect(db_path, read_only=True)) as con:
            district, rest = _find_district(text, _districts(con))
            words = _keywords(rest)
            kind = _kind(text)
            branches = atms = []
            total_b = total_a = 0
            if kind in ("branch", "any"):
                total_b, branches = _search(con, "branches", ["branch_name", "address"], district, words, limit)
            if kind in ("atm", "any"):
                total_a, atms = _search(con, "atms", ["atm_name", "related_branch"], district, words, limit)
            # A word that is neither a district nor a place (e.g. "dhanmondi" in an ATM name only) can make
            # the combined search empty: try again with the district alone.
            if district and words and not branches and not atms:
                if kind in ("branch", "any"):
                    total_b, branches = _search(con, "branches", ["branch_name", "address"], district, [], limit)
                if kind in ("atm", "any"):
                    total_a, atms = _search(con, "atms", ["atm_name", "related_branch"], district, [], limit)
    except sqlite3.Error as error:
        return {"status": "error", "message": f"Location search is unavailable ({error}). "
                                              "Run: python scripts/build_locations.py"}

    if not district and not words:
        return {"status": "invalid_input", "kind": kind,
                "message": "Please tell me the district, area or branch name, for example 'ATM in Gulshan' "
                           "or 'branch in Bogura'."}
    if not branches and not atms:
        place = district or " ".join(words)
        return {"status": "not_found", "kind": kind, "district": district, "branches": [], "atms": [],
                "message": f"I could not find a Sonali Bank {'ATM' if kind == 'atm' else 'branch or ATM'} "
                           f"matching '{place}'. Please check the spelling or try the district name."}
    return {"status": "ok", "kind": kind, "district": district, "branches": branches, "atms": atms,
            "total_branches": total_b, "total_atms": total_a,
            "message": f"Found {total_b} branch(es) and {total_a} ATM(s)."}
