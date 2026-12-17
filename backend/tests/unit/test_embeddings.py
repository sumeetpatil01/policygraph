"""Unit tests for embedding providers."""

from __future__ import annotations

import math

import numpy as np
from app.services.embeddings import HashEmbeddingProvider, get_embedding_provider


def _cosine(a: list[float], b: list[float]) -> float:
    return float(np.dot(a, b))


def test_hash_provider_is_deterministic_and_sized() -> None:
    provider = HashEmbeddingProvider(64)
    first = provider.embed_texts(["policy coverage deductible"])[0]
    second = provider.embed_texts(["policy coverage deductible"])[0]
    assert first == second
    assert len(first) == 64


def test_hash_provider_normalizes_vectors() -> None:
    provider = HashEmbeddingProvider(128)
    vector = provider.embed_query("collision coverage")
    norm = math.sqrt(sum(value * value for value in vector))
    assert abs(norm - 1.0) < 1e-6


def test_hash_more_similar_text_scores_higher() -> None:
    provider = HashEmbeddingProvider(512)
    query = provider.embed_query("collision deductible policy POL-1001")
    near = _cosine(
        query, provider.embed_query("the collision deductible of policy POL-1001 is 500")
    )
    far = _cosine(query, provider.embed_query("roadside assistance towing service"))
    assert near > far


def test_configured_provider_is_hash_in_tests() -> None:
    provider = get_embedding_provider()
    assert provider.name == "hash"
    assert provider.dimension == 384


def test_empty_text_produces_zero_vector() -> None:
    provider = HashEmbeddingProvider(32)
    vector = provider.embed_query("")
    assert len(vector) == 32
    assert all(value == 0.0 for value in vector)
