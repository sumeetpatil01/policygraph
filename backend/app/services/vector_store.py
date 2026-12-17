"""Vector store interface and a ChromaDB implementation.

Vectors are persisted locally under ``CHROMA_DIR``. The collection name encodes
the embedding provider and dimension so switching providers never mixes vectors
of different dimensions.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import ProviderNotConfiguredError
from app.core.logging import get_logger
from app.services.embeddings import get_embedding_provider

logger = get_logger(__name__)


@dataclass
class VectorMatch:
    """A single vector-search hit with provenance metadata."""

    chunk_id: str
    document_id: str
    score: float
    distance: float
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def page_number(self) -> int | None:
        value = self.metadata.get("page_number")
        return int(value) if value not in (None, "") else None


class VectorStore(ABC):
    """Interface for a persistent vector index."""

    @abstractmethod
    def add(
        self,
        *,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> int:
        """Upsert vectors and return the number written."""

    @abstractmethod
    def query(
        self, *, embedding: list[float], top_k: int, where: dict[str, Any] | None = None
    ) -> list[VectorMatch]:
        """Return the top-k nearest vectors."""

    @abstractmethod
    def count(self) -> int:
        """Return the number of stored vectors."""

    @abstractmethod
    def delete_document(self, document_id: str) -> int:
        """Delete all vectors for a document; return the number removed."""

    @abstractmethod
    def reset(self) -> None:
        """Remove all vectors."""


class ChromaVectorStore(VectorStore):
    """Local persistent vector store backed by ChromaDB."""

    def __init__(self, path: Path, collection_name: str) -> None:
        try:
            import chromadb
        except Exception as exc:  # noqa: BLE001
            raise ProviderNotConfiguredError(
                "Vector search requires 'chromadb'. Install it with "
                "'pip install -r requirements.txt'."
            ) from exc
        self.collection_name = collection_name
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name, metadata={"hnsw:space": "cosine"}
        )

    def add(
        self,
        *,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> int:
        if not ids:
            return 0
        self._collection.upsert(
            ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas
        )
        return len(ids)

    def query(
        self, *, embedding: list[float], top_k: int, where: dict[str, Any] | None = None
    ) -> list[VectorMatch]:
        if top_k <= 0 or self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=min(top_k, self.count()),
            where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        matches: list[VectorMatch] = []
        for index, chunk_id in enumerate(ids):
            distance = float(distances[index]) if index < len(distances) else 1.0
            metadata = dict(metadatas[index] or {}) if index < len(metadatas) else {}
            matches.append(
                VectorMatch(
                    chunk_id=chunk_id,
                    document_id=str(metadata.get("document_id", "")),
                    score=round(1.0 - distance, 6),
                    distance=distance,
                    text=documents[index] if index < len(documents) else "",
                    metadata=metadata,
                )
            )
        return matches

    def count(self) -> int:
        return int(self._collection.count())

    def delete_document(self, document_id: str) -> int:
        before = self.count()
        self._collection.delete(where={"document_id": document_id})
        return before - self.count()

    def reset(self) -> None:
        self._client.delete_collection(self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )


def current_collection_name() -> str:
    """Collection name that encodes the active embedding provider + dimension."""
    provider = get_embedding_provider()
    return f"policygraph_chunks_{provider.name}_{provider.dimension}"


def build_chunk_metadata(
    *,
    document_id: str,
    chunk_index: int,
    page_number: int | None,
    source_name: str,
    doc_type: str = "",
    policy_id: str | None = None,
    customer_id: str | None = None,
    effective_date: str | None = None,
    expiry_date: str | None = None,
) -> dict[str, Any]:
    """Build a Chroma-safe metadata dict (no ``None`` values)."""
    metadata: dict[str, Any] = {
        "document_id": document_id,
        "chunk_index": int(chunk_index),
        "source_name": source_name or "",
        "doc_type": doc_type or "",
        "policy_id": policy_id or "",
        "customer_id": customer_id or "",
        "effective_date": effective_date or "",
        "expiry_date": expiry_date or "",
    }
    if page_number is not None:
        metadata["page_number"] = int(page_number)
    return metadata


_STORE_CACHE: dict[tuple[str, str], VectorStore] = {}


def get_vector_store() -> VectorStore:
    """Return a cached vector store for the current settings.

    Caching avoids creating multiple Chroma clients for the same path/collection
    within a process.
    """
    settings = get_settings()
    settings.chroma_path.mkdir(parents=True, exist_ok=True)
    name = current_collection_name()
    key = (str(settings.chroma_path), name)
    store = _STORE_CACHE.get(key)
    if store is None:
        store = ChromaVectorStore(settings.chroma_path, name)
        _STORE_CACHE[key] = store
    return store


def reset_vector_store_cache() -> None:
    """Clear the cached vector stores (used by tests)."""
    _STORE_CACHE.clear()


def delete_document_vectors(document_id: str) -> int:
    """Best-effort deletion of a document's vectors; never raises."""
    try:
        return get_vector_store().delete_document(document_id)
    except Exception as exc:  # noqa: BLE001 - deletion must not break the request
        logger.warning("could not delete vectors for %s: %s", document_id, type(exc).__name__)
        return 0

