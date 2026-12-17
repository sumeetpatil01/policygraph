"""Vector retrieval over the chunk index."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings
from app.services.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.vector_store import VectorStore, get_vector_store


@dataclass
class RetrievedChunk:
    """A chunk returned by retrieval, with provenance."""

    chunk_id: str
    document_id: str
    page_number: int | None
    chunk_index: int
    source_name: str
    doc_type: str | None
    policy_id: str | None
    score: float
    text: str


def _build_where(filters: object | None) -> dict[str, object] | None:
    where: dict[str, object] = {}
    if filters is not None:
        doc_type = getattr(filters, "document_type", None)
        policy_id = getattr(filters, "policy_id", None)
        if doc_type:
            where["doc_type"] = doc_type
        if policy_id:
            where["policy_id"] = policy_id
    return where or None


class VectorRetriever:
    """Semantic search over stored document chunks."""

    def __init__(
        self,
        store: VectorStore | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.store = store or get_vector_store()
        self.embedder = embedder or get_embedding_provider()

    @property
    def index_size(self) -> int:
        return self.store.count()

    def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        filters: object | None = None,
    ) -> list[RetrievedChunk]:
        """Return the top-k most similar chunks (empty list on an empty index)."""
        settings = get_settings()
        k = top_k if top_k is not None else settings.default_top_k
        k = max(1, min(k, settings.max_top_k))

        if self.store.count() == 0:
            return []

        embedding = self.embedder.embed_query(query)
        matches = self.store.query(embedding=embedding, top_k=k, where=_build_where(filters))

        results: list[RetrievedChunk] = []
        for match in matches:
            metadata = match.metadata
            results.append(
                RetrievedChunk(
                    chunk_id=match.chunk_id,
                    document_id=match.document_id,
                    page_number=match.page_number,
                    chunk_index=int(metadata.get("chunk_index", 0) or 0),
                    source_name=str(metadata.get("source_name", "")),
                    doc_type=(metadata.get("doc_type") or None),
                    policy_id=(metadata.get("policy_id") or None),
                    score=match.score,
                    text=match.text,
                )
            )
        return results
