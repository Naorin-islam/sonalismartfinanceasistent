"""Tests for Phase 3 (document processing) and Phase 8 (locations) using small temporary files."""
import pytest

from Model import document_processor as dp
from Model import location_db

HTML = b"""<html><body><nav>Home Login</nav><h1>Personal Loan</h1><p>Flexible loans.</p>
<h3>Eligibility</h3><ul><li>Permanent government employees with at least five years of service.</li>
<li>Employees of autonomous bodies and state owned banks are also eligible for this loan.</li></ul>
<h3>Documents</h3><p>NID copy, two photos, salary certificate and the guarantor's NID are needed for the loan.</p>
<footer>Copyright Sonali Bank</footer><script>var x=1;</script></body></html>"""


def test_html_sections_and_noise_removed():
    blocks = dp.extract_html(HTML)
    text = " ".join(b["text"] for b in blocks)
    assert [b["section"] for b in blocks] == ["Personal Loan", "Eligibility", "Documents"]
    assert "var x" not in text and "Copyright" not in text and "Login" not in text


def test_split_words_overlap():
    pieces = dp.split_words(" ".join(str(i) for i in range(100)), size=40, overlap=10)
    assert len(pieces) == 3 and pieces[1].split()[0] == "30" and pieces[-1].split()[-1] == "99"


@pytest.mark.parametrize("text,quality", [
    ("The card holder shall pay the annual fee of the card as per the schedule of charges of the bank.", "ok"),
    ("সোনালী ব্যাংক পিএলসি একটি রাষ্ট্রায়ত্ত বাণিজ্যিক ব্যাংক", "bangla"),
    ("mfqtfr{TqoPteEft frw tg qtf grn cni tr ql a nt s O ffi a b qrbrr va l fut f r rrQfi ul6l tRqa", "unreadable"),
    ("", "unreadable"),
])
def test_text_quality(text, quality):
    assert dp.text_quality(text) == quality


def test_chunk_source_keeps_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(dp.config, "RAW_DIR", tmp_path)
    monkeypatch.setattr(dp.config, "MIN_CHUNK_WORDS", 5)
    (tmp_path / "L.html").write_bytes(HTML)
    src = dp.Source("LOAN-X", "Personal Loan", "loan", "html", "https://www.sonalibank.com.bd/x.php", "L.html")
    report = {}
    chunks = dp.chunk_source(src, report)
    assert chunks and report["LOAN-X"]["status"] == "processed"
    c = chunks[0]
    assert c["chunk_id"].startswith("LOAN-X_p01_c") and c["url"].endswith("x.php") and c["category"] == "loan"
    assert c["text"].startswith("Personal Loan")


def test_register_rejects_unofficial_links(tmp_path):
    from Model.source_register import load_register
    f = tmp_path / "reg.csv"
    f.write_text("source_id,title,category,source_type,url,file_name,notes\n"
                 "X-1,Fake,loan,html,https://example.com/a,a.html,\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_register(f)


def test_real_register_is_valid():
    from Model.source_register import load_register
    assert len(load_register()) >= 10


@pytest.fixture
def loc_db(tmp_path):
    b = tmp_path / "b.csv"
    a = tmp_path / "a.csv"
    b.write_text("branch_code,branch_name,district,division,address,routing_number,phone,source_url,verified,collected_on\n"
                 "1,BOGURA CORPORATE BRANCH,Bogura,Rajshahi,Satmatha Bogura,111,Tel 1,u,1,d\n"
                 "2,GULSHAN CORPORATE BRANCH,Dhaka,Dhaka,Gulshan Avenue Dhaka,222,,u,1,d\n"
                 "3,NO ADDRESS BRANCH,Dhaka,Dhaka,,333,,u,1,d\n", encoding="utf-8")
    a.write_text("atm_code,atm_name,district,division,address,related_branch,latitude,longitude,source_url,verified,collected_on\n"
                 "A1,Sylhet Br ATM,Sylhet,Sylhet,,Sylhet Branch,24.9,91.8,u,1,d\n", encoding="utf-8")
    db = tmp_path / "loc.db"
    counts = location_db.build_database(db, b, a)
    assert counts == {"branches": 2, "atms": 1, "skipped": 1}
    return db


@pytest.mark.parametrize("q,status,first", [
    ("branch in Bogra", "ok", "BOGURA CORPORATE BRANCH"),
    ("Where is the Gulshan branch?", "ok", "GULSHAN CORPORATE BRANCH"),
    ("ATM in Sylhet", "ok", "Sylhet Br ATM"),
    ("branch in Atlantis", "not_found", None),
    ("where is the branch", "invalid_input", None),
    ("", "invalid_input", None),
    ("' OR 1=1 --", "not_found", None),
])
def test_location_search(loc_db, q, status, first):
    r = location_db.search_locations(q, db_path=loc_db)
    assert r["status"] == status
    if first:
        rows = r["branches"] + r["atms"]
        assert (rows[0].get("branch_name") or rows[0].get("atm_name")) == first


def test_location_missing_database(tmp_path):
    assert location_db.search_locations("branch in Bogura", db_path=tmp_path / "none.db")["status"] == "error"
