"""Unit tests for evaluation metrics with hand-computed fixtures."""

from __future__ import annotations

from app.evaluation import metrics


def test_prf1_basic() -> None:
    precision, recall, f1 = metrics.prf1(3, 1, 1)
    assert abs(precision - 0.75) < 1e-9
    assert abs(recall - 0.75) < 1e-9
    assert abs(f1 - 0.75) < 1e-9


def test_prf1_with_no_predictions() -> None:
    assert metrics.prf1(0, 0, 0) == (0.0, 0.0, 0.0)


def test_set_prf1() -> None:
    precision, recall, _ = metrics.set_prf1({"a", "b", "c"}, {"a", "b", "d"})
    assert abs(precision - 2 / 3) < 1e-9
    assert abs(recall - 2 / 3) < 1e-9


def test_retrieval_recall_and_precision() -> None:
    relevant = {"d1", "d2"}
    retrieved = ["d1", "x", "d2", "y"]
    assert metrics.retrieval_recall_at_k(relevant, retrieved, 4) == 1.0
    assert metrics.retrieval_recall_at_k(relevant, retrieved, 1) == 0.5
    assert metrics.retrieval_precision_at_k(relevant, retrieved, 4) == 0.5
    assert metrics.retrieval_recall_at_k(set(), retrieved, 4) is None


def test_answer_point_coverage() -> None:
    coverage, matched = metrics.answer_point_coverage(
        ["collision", "roadside"], "The collision coverage applies here."
    )
    assert abs(coverage - 0.5) < 1e-9
    assert matched == ["collision"]
    assert metrics.answer_point_coverage([], "anything") == (None, [])


def test_citation_precision() -> None:
    citations = [
        {"document_id": "DOC-1", "chunk_id": "C1"},
        {"document_id": "DOC-9", "chunk_id": "C9"},
    ]
    assert metrics.citation_precision(citations, {"DOC-1"}) == 0.5
    assert metrics.citation_precision([], {"DOC-1"}) is None
    assert metrics.citation_precision(citations, set()) is None


def test_citation_coverage() -> None:
    value = metrics.citation_coverage(
        ["collision", "roadside"], ["the collision deductible is 500"]
    )
    assert value == 0.5


def test_abstention_correct() -> None:
    assert metrics.abstention_correct("insufficient_evidence", "insufficient_evidence")
    assert metrics.abstention_correct("answered", "answered")
    assert not metrics.abstention_correct("answered", "insufficient_evidence")
    assert metrics.abstention_correct("insufficient_evidence", "needs_clarification")


def test_mean_and_percentile() -> None:
    assert metrics.mean([1, 2, None, 3]) == 2
    assert metrics.mean([None, None]) is None
    assert metrics.percentile([1, 2, 3, 4], 50) == 3
    assert metrics.percentile([10], 95) == 10
    assert metrics.percentile([], 95) is None
