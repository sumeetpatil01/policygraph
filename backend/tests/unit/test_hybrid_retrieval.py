"""Unit tests for hybrid retrieval helpers."""

from __future__ import annotations

from app.services.hybrid_retrieval import GRAPH_WEIGHT, VECTOR_WEIGHT, detect_entity_ids


def test_detect_entity_ids() -> None:
    detected = detect_entity_ids("Which claims for CUST-0001 under POL-1001 and VEH-3001?")
    assert detected["Customer"] == ["CUST-0001"]
    assert detected["Policy"] == ["POL-1001"]
    assert detected["Vehicle"] == ["VEH-3001"]


def test_detect_no_ids() -> None:
    assert detect_entity_ids("how do deductibles work in general") == {}


def test_weights_are_normalized_between_zero_and_one() -> None:
    assert 0 < VECTOR_WEIGHT < 1
    assert 0 < GRAPH_WEIGHT < 1
