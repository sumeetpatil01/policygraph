"""Unit tests for the deterministic synthetic dataset."""

from __future__ import annotations

from app.services.synthetic_dataset import (
    build_dataset,
    validate_dataset,
)


def test_dataset_is_deterministic() -> None:
    first = build_dataset()
    second = build_dataset()
    assert [d.document_id for d in first.documents] == [d.document_id for d in second.documents]
    assert first.claims == second.claims
    assert first.customers == second.customers


def test_dataset_meets_minimum_counts() -> None:
    dataset = build_dataset()
    assert len(dataset.customers) >= 5
    assert len(dataset.policies) >= 5
    assert len(dataset.vehicles) >= 5
    assert len(dataset.claims) >= 8
    assert len(dataset.coverages) >= 5
    assert len(dataset.documents) >= 12


def test_dataset_referential_integrity() -> None:
    assert validate_dataset(build_dataset()) == []


def test_every_document_is_labelled_synthetic() -> None:
    dataset = build_dataset()
    for document in dataset.documents:
        assert "SYNTHETIC" in document.pages[0].upper()


def test_dataset_is_mutable_copy() -> None:
    # build_dataset must return copies so callers cannot mutate module state.
    dataset = build_dataset()
    dataset.customers[0]["canonical_name"] = "MUTATED"
    assert build_dataset().customers[0]["canonical_name"] != "MUTATED"
