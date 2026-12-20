"""Phase 4: embeddings + ChromaDB knowledge base, and the search function used by the backend.

search_chunks(question) -> list of {text, title, section, category, page, url, chunk_id, score}
(best first; an empty list means nothing relevant was found).
"""
import config


class KnowledgeBaseNotReady(RuntimeError):
    """The ChromaDB collection has not been built yet (run scripts/build_knowledge_base.py)."""


class OllamaEmbedding:
    """Embedding function that uses a local Ollama model, e.g. EMBEDDING_MODEL=ollama:bge-m3 (multilingual)."""

    def __init__(self, model):
        self.model = model

    def __call__(self, input):  # ChromaDB calls embedding functions with a list of texts named `input`
        import requests

        response = requests.post(f"{config.OLLAMA_URL}/api/embed",
                                 json={"model": self.model, "input": list(input)}, timeout=300)
        response.raise_for_status()
        return response.json()["embeddings"]

    @staticmethod
    def name():
        return "ollama"

    def get_config(self):
        return {"model": self.model}

    @staticmethod
    def build_from_config(cfg):
        return OllamaEmbedding(cfg["model"])

    def is_legacy(self):
        return False


def embedding_function(name=None):
    name = name or config.EMBEDDING_MODEL
    if name.startswith("ollama:"):
        return OllamaEmbedding(name.split(":", 1)[1])
    from chromadb.utils import embedding_functions

    return embedding_functions.DefaultEmbeddingFunction()  # all-MiniLM-L6-v2 (ONNX, CPU)


def _client(path=None):
    import chromadb

    return chromadb.PersistentClient(path=str(path or config.CHROMA_DIR))


def build_index(chunks, path=None, collection_name=None, embedder=None) -> int:
    """Delete and rebuild the collection so there are never stale or duplicate chunks."""
    client = _client(path)
    name = collection_name or config.COLLECTION_NAME
    try:
        client.delete_collection(name)
    except Exception:  # the collection does not exist yet; the error type differs between versions
        pass
    collection = client.create_collection(
        name, embedding_function=embedder or embedding_function(),
        metadata={"hnsw:space": "cosine", "embedding_model": config.EMBEDDING_MODEL})
    batch = 64
    for start in range(0, len(chunks), batch):
        part = chunks[start:start + batch]
        collection.add(
            ids=[c["chunk_id"] for c in part],
            documents=[c["text"] for c in part],
            metadatas=[{k: c.get(k, "") for k in ("source_id", "title", "category", "section", "page", "url", "language")}
                       for c in part],
        )
    return collection.count()


_collection_cache = {}


def _collection(path=None, collection_name=None, embedder=None):
    key = (str(path or config.CHROMA_DIR), collection_name or config.COLLECTION_NAME)
    if key not in _collection_cache:
        try:
            _collection_cache[key] = _client(path).get_collection(
                key[1], embedding_function=embedder or embedding_function())
        except Exception as error:
            raise KnowledgeBaseNotReady(
                "The knowledge base is not built yet. Run: python scripts/build_knowledge_base.py") from error
    return _collection_cache[key]


def search_chunks(question, top_k=None, category=None, min_score=None, path=None, collection_name=None, embedder=None):
    """Return the most relevant chunks for a question, best first, dropping weak matches."""
    question = (question or "").strip()
    if not question:
        return []
    collection = _collection(path, collection_name, embedder)
    if collection.count() == 0:
        return []
    min_score = config.MIN_SCORE if min_score is None else min_score
    result = collection.query(
        query_texts=[question],
        n_results=min(top_k or config.TOP_K, collection.count()),
        where={"category": category} if category else None,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for chunk_id, text, meta, distance in zip(result["ids"][0], result["documents"][0],
                                              result["metadatas"][0], result["distances"][0]):
        score = round(1 - float(distance), 3)
        if score >= min_score:
            hits.append({"chunk_id": chunk_id, "text": text, "score": score, **meta})
    return hits
