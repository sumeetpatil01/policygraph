"""Deterministic evaluation metrics.

All functions are pure and unit-tested against hand-computed fixtures. Reported
values always come from actually running the pipeline — never hardcoded.
"""

from __future__ import annotations

from collections.abc import Iterable


# --------------------------------------------------------------------------- #
# Classification metrics
# --------------------------------------------------------------------------- #
def prf1(true_positives: int, false_positives: int, false_negatives: int) -> tuple[float, float, float]:
    """Return (precision, recall, f1) from raw counts."""
    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) else 0.0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return precision, recall, f1


def set_prf1(expected: set[str], predicted: set[str]) -> tuple[float, float, float]:
    """Precision/recall/F1 comparing two sets of string identifiers."""
    true_positives = len(expected & predicted)
    false_positives = len(predicted - expected)
    false_negatives = len(expected - predicted)
    return prf1(true_positives, false_positives, false_negatives)


# --------------------------------------------------------------------------- #
# Retrieval metrics
# --------------------------------------------------------------------------- #
def retrieval_recall_at_k(relevant: set[str], retrieved: list[str], k: int) -> float | None:
    """Fraction of relevant items present in the top-k retrieved items."""
    if not relevant:
        return None
    top = retrieved[:k]
    return len(relevant & set(top)) / len(relevant)


def retrieval_precision_at_k(relevant: set[str], retrieved: list[str], k: int) -> float | None:
    """Fraction of the top-k retrieved items that are relevant."""
    top = retrieved[:k]
    if not top:
        return None
    return len(relevant & set(top)) / len(top)


# --------------------------------------------------------------------------- #
# Answer / citation metrics
# --------------------------------------------------------------------------- #
def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def matched_points(points: Iterable[str], answer: str) -> list[str]:
    """Return the subset of ``points`` present in ``answer`` (substring, case-insensitive)."""
    normalized = _normalize(answer)
    return [point for point in points if _normalize(point) in normalized]


def answer_point_coverage(points: list[str], answer: str) -> tuple[float | None, list[str]]:
    """Fraction of expected factual points present in the answer."""
    if not points:
        return None, []
    matched = matched_points(points, answer)
    return len(matched) / len(points), matched


def citation_precision(citations: list[dict[str, str]], relevant: set[str]) -> float | None:
    """Fraction of returned citations that reference a relevant document/chunk."""
    if not citations or not relevant:
        return None
    hits = 0
    for citation in citations:
        if citation.get("document_id") in relevant or citation.get("chunk_id") in relevant:
            hits += 1
    return hits / len(citations)


def citation_coverage(points: list[str], cited_texts: list[str]) -> float | None:
    """Fraction of expected answer points supported by at least one cited passage."""
    if not points:
        return None
    combined = _normalize(" ".join(cited_texts))
    supported = [point for point in points if _normalize(point) in combined]
    return len(supported) / len(points)


def abstention_correct(expected_status: str, predicted_status: str) -> bool:
    """True when predicted abstention matches the expected abstention behaviour."""
    expected_abstain = expected_status != "answered"
    predicted_abstain = predicted_status != "answered"
    return expected_abstain == predicted_abstain


# --------------------------------------------------------------------------- #
# Aggregation helpers
# --------------------------------------------------------------------------- #
def mean(values: Iterable[float | None]) -> float | None:
    """Mean of the non-None values, or None if there are none."""
    clean = [value for value in values if value is not None]
    if not clean:
        return None
    return sum(clean) / len(clean)


def percentile(values: list[float], pct: float) -> float | None:
    """Nearest-rank percentile (pct in 0..100), or None for an empty list."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, round((pct / 100) * (len(ordered) - 1))))
    return ordered[rank]
