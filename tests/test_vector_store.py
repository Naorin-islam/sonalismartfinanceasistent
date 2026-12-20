"""Phase 4: build a tiny ChromaDB index in a temporary folder and search it (uses the default embedding model)."""
import pytest

from Model import vector_store

CHUNKS = [
    {"chunk_id": "a", "text": "Savings account minimum initial deposit is BDT 1,000.", "title": "Deposit Accounts",
     "category": "deposit", "section": "Savings", "page": 1, "url": "u1", "source_id": "DEP", "language": "en"},
    {"chunk_id": "b", "text": "Personal loan requires NID, photos and a salary certificate.", "title": "Personal Loan",
     "category": "loan", "section": "Documents", "page": 1, "url": "u2", "source_id": "LOAN", "language": "en"},
    {"chunk_id": "c", "text": "Branches stay open from 10 am to 4 pm on working days.", "title": "Branch hours",
     "category": "service", "section": "", "page": 1, "url": "u3", "source_id": "SVC", "language": "en"},
]


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    path = tmp_path_factory.mktemp("chroma")
    assert vector_store.build_index(CHUNKS, path=path, collection_name="test_docs") == 3
    assert vector_store.build_index(CHUNKS, path=path, collection_name="test_docs") == 3  # rebuild: no duplicates
    return path


def test_search_finds_relevant_chunk(index):
    hits = vector_store.search_chunks("what documents for a personal loan", path=index, collection_name="test_docs", min_score=0)
    assert hits[0]["chunk_id"] == "b" and hits[0]["title"] == "Personal Loan" and 0 < hits[0]["score"] <= 1


def test_category_filter(index):
    hits = vector_store.search_chunks("minimum deposit", category="deposit", path=index, collection_name="test_docs", min_score=0)
    assert {h["category"] for h in hits} == {"deposit"}


def test_unrelated_question_is_dropped(index):
    assert vector_store.search_chunks("who won the football world cup", path=index, collection_name="test_docs",
                                      min_score=0.5) == []


def test_empty_question(index):
    assert vector_store.search_chunks("  ", path=index, collection_name="test_docs") == []


def test_missing_index(tmp_path):
    with pytest.raises(vector_store.KnowledgeBaseNotReady):
        vector_store.search_chunks("loan", path=tmp_path / "nothing", collection_name="missing")
