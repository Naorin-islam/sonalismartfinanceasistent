"""Phase 6 backend tests. Retrieval, the model and the location search are replaced by fakes."""
from Controller import answer_question, prompt_builder

CHUNKS = [
    {"chunk_id": "LOAN-01_p01_c004", "title": "Personal Loan", "section": "Borrower's Documents",
     "text": "Personal Loan > Borrower's Documents\nNID copy, 2 photos, salary certificate. Loan BDT 1,00,000 to 20,00,000.",
     "url": "https://www.sonalibank.com.bd/loan-and-advances/personal-loan.php", "page": 1, "score": 0.55,
     "category": "loan"},
    {"chunk_id": "LOAN-01_p01_c005", "title": "Personal Loan", "section": "Processing Fee & Other Charges",
     "text": "Personal Loan > Processing Fee\nNo processing fee is charged by the Bank.",
     "url": "https://www.sonalibank.com.bd/loan-and-advances/personal-loan.php", "page": 1, "score": 0.43,
     "category": "loan"},
]


def search_ok(_):
    return CHUNKS


def search_empty(_):
    return []


def search_broken(_):
    raise RuntimeError("The knowledge base is not built yet.")


def model_says(text):
    def generate(system, user):
        generate.calls.append((system, user))
        return text
    generate.calls = []
    return generate


def model_down(system, user):
    raise RuntimeError("Ollama is not running.")


def ask(q, **kw):
    kw.setdefault("search", search_ok)
    kw.setdefault("generate", model_says("You need your NID, 2 photos and a salary certificate [1]."))
    kw.setdefault("find_locations", lambda q: {"status": "not_found", "message": "none", "kind": "any"})
    return answer_question(q, **kw)


def test_grounded_answer_with_cited_source():
    r = ask("What documents do I need for a personal loan?")
    assert r["status"] == "answered"
    assert r["sources"] == [{"title": "Personal Loan", "section": "Borrower's Documents",
                             "url": CHUNKS[0]["url"], "page": 1, "score": 0.55}]
    assert "notice" not in r


def test_prompt_contains_rules_question_and_numbered_context():
    gen = model_says("ok [1]")
    ask("documents for personal loan?", generate=gen)
    system, user = gen.calls[0]
    assert system == prompt_builder.SYSTEM_PROMPT
    assert "ONLY the numbered context" in system and prompt_builder.NO_INFO_PHRASE in system
    assert "[1] Personal Loan > Borrower's Documents" in user and "[2] Personal Loan > Processing Fee" in user
    assert "Question: documents for personal loan?" in user


def test_no_retrieval_result_gives_fallback_without_calling_model():
    gen = model_says("should not be used")
    r = ask("What is the weather in Paris?", search=search_empty, generate=gen)
    assert r["status"] == "no_information" and r["sources"] == [] and gen.calls == []
    assert "contact" in r["answer"].lower()


def test_model_says_not_in_context_becomes_fallback():
    r = ask("Car loan for a Tesla?", generate=model_says(prompt_builder.NO_INFO_PHRASE))
    assert r["status"] == "no_information" and r["sources"] == []


def test_empty_model_output_becomes_fallback():
    assert ask("personal loan documents", generate=model_says("   "))["status"] == "no_information"


def test_model_unavailable_shows_passages_not_a_crash():
    r = ask("personal loan documents", generate=model_down)
    assert r["status"] == "error" and "NID copy" in r["answer"] and r["sources"]
    assert "Ollama" in r["notice"]


def test_knowledge_base_missing_is_an_error_reply():
    r = ask("personal loan documents", search=search_broken)
    assert r["status"] == "error" and "not built" in r["notice"]


def test_invented_figure_is_flagged():
    r = ask("What is the personal loan limit?", generate=model_says("The limit is BDT 50,00,000 [1]."))
    assert r["status"] == "answered" and "50,00,000" in r["notice"]


def test_figure_from_context_is_not_flagged():
    r = ask("What is the personal loan range?", generate=model_says("From BDT 1,00,000 to 20,00,000 [1]."))
    assert "could not be matched" not in r.get("notice", "")


def test_rate_question_gets_confirm_notice():
    r = ask("What is the processing fee?", generate=model_says("No processing fee is charged [2]."))
    assert "confirm" in r["notice"] and r["sources"][0]["section"] == "Processing Fee & Other Charges"


def test_unsafe_question_never_reaches_retrieval_or_model():
    gen = model_says("x")
    calls = []
    r = ask("my otp is 551234", generate=gen, search=lambda q: calls.append(q) or CHUNKS)
    assert r["status"] == "refused" and calls == [] and gen.calls == []


def test_location_answer_is_built_from_database_records():
    result = {"status": "ok", "kind": "atm", "total_branches": 0, "total_atms": 1, "branches": [],
              "atms": [{"atm_name": "Sylhet ATM", "district": "Sylhet", "related_branch": "Sylhet Branch",
                        "latitude": 24.9, "longitude": 91.8, "source_url": "https://www.sonalibank.com.bd/atm_location.php"}]}
    gen = model_says("x")
    r = ask("ATM in Sylhet", find_locations=lambda q: result, generate=gen)
    assert r["status"] == "location" and "Sylhet ATM" in r["answer"] and "maps?q=24.9,91.8" in r["answer"]
    assert gen.calls == [] and r["sources"][0]["url"].endswith("atm_location.php")


def test_location_not_found_suggests_branch_search():
    r = ask("ATM in Gulshan", find_locations=lambda q: {"status": "not_found", "kind": "atm", "message": "No ATM."})
    assert r["status"] == "no_information" and "branch in Gulshan" in r["answer"]


def test_location_database_missing():
    def broken(q):
        raise RuntimeError("no db")
    assert ask("branch in Bogura", find_locations=broken)["status"] == "error"


def test_context_is_limited(monkeypatch):
    import config
    monkeypatch.setattr(config, "MAX_CONTEXT_CHARS", 150)
    gen = model_says("ok [1]")
    ask("personal loan", generate=gen, search=lambda q: CHUNKS * 3)
    assert "[2]" not in gen.calls[0][1]  # only the first chunk fits, duplicates removed


def test_every_reply_has_the_contract_fields():
    for q in ["", "hi", "loan", "personal loan documents", "ATM in Sylhet", "my pin is 1234"]:
        r = ask(q)
        assert {"status", "answer", "sources", "route", "category", "latency_ms"} <= r.keys()


def test_no_info_sentence_after_a_real_answer_is_removed():
    r = ask("personal loan documents", generate=model_says(
        "- NID copy [1]\n- Two photos [1]\n\nI don't have that information in the Sonali Bank documents I can use. [1]"))
    assert r["status"] == "answered" and "don't have" not in r["answer"] and "NID copy" in r["answer"]
