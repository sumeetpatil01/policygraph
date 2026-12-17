"""Unit tests for the golden evaluation dataset."""

from __future__ import annotations

from app.evaluation.dataset import dataset_summary, load_dataset


def test_dataset_has_minimum_cases() -> None:
    dataset = load_dataset()
    assert len(dataset.cases) >= 30


def test_dataset_case_ids_unique_and_fields_present() -> None:
    dataset = load_dataset()
    ids = [case.case_id for case in dataset.cases]
    assert len(set(ids)) == len(ids)
    for case in dataset.cases:
        assert case.question.strip()
        assert case.expected_status in {"answered", "insufficient_evidence", "needs_clarification"}
        assert case.tags


def test_dataset_covers_required_tags() -> None:
    summary = dataset_summary(load_dataset())
    tag_counts = summary["tag_counts"]
    for required in [
        "simple_lookup",
        "multi_hop",
        "missing_evidence",
        "ambiguous",
        "conflict",
        "prompt_injection",
    ]:
        assert tag_counts.get(required, 0) >= 1, f"missing required tag {required}"
