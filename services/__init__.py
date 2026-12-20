"""Frontend service layer.

`backend_client` is the only place that knows how to talk to Member 5's RAG
module. The UI never imports ChromaDB, Ollama or prompt code directly.
"""

from .backend_client import BackendResponse, Source, ask, get_backend_status

__all__ = ["BackendResponse", "Source", "ask", "get_backend_status"]
