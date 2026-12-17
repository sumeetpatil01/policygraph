"""Configurable embedding providers.

Providers are isolated behind a small interface so the rest of the application
never depends on a specific vendor. Four providers are supported:

- ``hash``                  : deterministic offline feature hashing (no downloads).
- ``sentence_transformers`` : local semantic model (optional extra).
- ``openai``                : hosted embeddings (optional, needs a key).
- ``auto``                  : sentence-transformers if importable, else ``hash``.

``hash`` is a lightweight lexical baseline for tests/CI and offline use. It is
NOT a semantic model and is never presented as one.
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from functools import lru_cache

import httpx
import numpy as np

from app.core.config import get_settings
from app.core.errors import ProviderNotConfiguredError
from app.core.logging import get_logger

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingProvider(ABC):
    """Interface implemented by every embedding backend."""

    name: str = "base"
    model: str = ""
    dimension: int = 384

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts, returning one vector per input."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        vectors = self.embed_texts([text])
        if not vectors:
            raise ProviderNotConfiguredError("Embedding provider returned no vectors.")
        return vectors[0]


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic offline feature-hashing embedding (lexical baseline)."""

    name = "hash"

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = max(16, dimension)
        self.model = f"hash-{self.dimension}"

    def _embed_one(self, text: str) -> list[float]:
        vector = np.zeros(self.dimension, dtype=np.float32)
        for token in _TOKEN_RE.findall(text.lower()):
            digest = hashlib.md5(token.encode("utf-8")).digest()  # noqa: S324 (not security)
            index = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vector[index] += sign
        norm = float(np.linalg.norm(vector))
        if norm > 0:
            vector /= norm
        return vector.tolist()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    """Local semantic embeddings via sentence-transformers (lazy import)."""

    name = "sentence_transformers"

    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except Exception as exc:  # noqa: BLE001 - report as a clean provider error
            raise ProviderNotConfiguredError(
                "EMBEDDING_PROVIDER=sentence_transformers requires the optional "
                "'sentence-transformers' package. Install it with "
                "'pip install -r requirements-embeddings.txt'."
            ) from exc
        self.model = model_name
        self._model = SentenceTransformer(model_name)
        dimension_getter = getattr(self._model, "get_embedding_dimension", None) or (
            self._model.get_sentence_embedding_dimension
        )
        self.dimension = int(dimension_getter())

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [vector.tolist() for vector in vectors]


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """Hosted embeddings via an OpenAI-compatible /embeddings endpoint."""

    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, timeout: float) -> None:
        if not api_key:
            raise ProviderNotConfiguredError(
                "EMBEDDING_PROVIDER=openai requires EMBEDDING_API_KEY (or LLM_API_KEY)."
            )
        self.model = model
        self._api_key = api_key
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._timeout = timeout
        self.dimension = 0

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(
            f"{self._base_url}/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self.model, "input": texts},
            timeout=self._timeout,
        )
        response.raise_for_status()
        data = response.json()["data"]
        vectors = [item["embedding"] for item in data]
        if vectors:
            self.dimension = len(vectors[0])
        return vectors


def _build_provider(name: str) -> EmbeddingProvider:
    settings = get_settings()
    if name in {"auto", "local", ""}:
        try:
            return SentenceTransformerEmbeddingProvider(settings.embedding_model)
        except ProviderNotConfiguredError:
            logger.warning(
                "sentence-transformers unavailable; using offline 'hash' embeddings "
                "(set EMBEDDING_PROVIDER explicitly to silence this)."
            )
            return HashEmbeddingProvider(settings.embedding_dimension)
    if name in {"hash", "offline"}:
        return HashEmbeddingProvider(settings.embedding_dimension)
    if name in {"sentence_transformers", "st"}:
        return SentenceTransformerEmbeddingProvider(settings.embedding_model)
    if name == "openai":
        model = settings.embedding_model
        if "/" in model:  # a sentence-transformers path is not an OpenAI model id
            model = "text-embedding-3-small"
        return OpenAIEmbeddingProvider(
            api_key=settings.embedding_api_key or settings.llm_api_key,
            model=model,
            base_url=settings.embedding_base_url or settings.llm_base_url,
            timeout=settings.embedding_timeout_seconds,
        )
    raise ProviderNotConfiguredError(f"Unknown EMBEDDING_PROVIDER '{name}'.")


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    """Return the configured embedding provider (cached)."""
    settings = get_settings()
    provider = (settings.embedding_provider or "auto").strip().lower()
    return _build_provider(provider)


def reset_embedding_provider() -> None:
    """Clear the cached provider (used by tests)."""
    get_embedding_provider.cache_clear()


def effective_provider_name() -> str:
    """Report the effective provider name without loading any model."""
    settings = get_settings()
    name = (settings.embedding_provider or "auto").strip().lower()
    if name in {"auto", "local", ""}:
        try:
            import sentence_transformers  # noqa: F401
        except Exception:  # noqa: BLE001
            return "hash"
        return "sentence_transformers"
    return name
