"""Evaluation schemas: golden dataset, per-case results, metrics, run reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ExpectedStatus = Literal["answered", "insufficient_evidence", "needs_clarification"]


class EvalCase(BaseModel):
    """A single labelled evaluation case."""

    case_id: str
    question: str
    expected_answer_points: list[str] = Field(default_factory=list)
    expected_entity_ids: list[str] = Field(default_factory=list)
    expected_relationships: list[list[str]] = Field(default_factory=list)  # [src, TYPE, tgt]
    relevant_document_ids: list[str] = Field(default_factory=list)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    expected_status: ExpectedStatus = "answered"
    tags: list[str] = Field(default_factory=list)


class EvalDataset(BaseModel):
    """A versioned golden dataset."""

    version: str
    name: str
    description: str = ""
    cases: list[EvalCase]


class EvalCaseResult(BaseModel):
    """The measured outcome for one case."""

    case_id: str
    question: str
    tags: list[str] = Field(default_factory=list)
    expected_status: str
    predicted_status: str
    answer: str
    expected_answer_points: list[str] = Field(default_factory=list)
    matched_answer_points: list[str] = Field(default_factory=list)
    answer_point_coverage: float | None = None
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    retrieved_document_ids: list[str] = Field(default_factory=list)
    retrieval_recall: float | None = None
    retrieval_precision: float | None = None
    citation_count: int = 0
    citation_precision: float | None = None
    citation_coverage: float | None = None
    abstained: bool = False
    abstention_correct: bool = True
    latency_ms: float = 0.0
    error: str | None = None


class EvalMetrics(BaseModel):
    """Dataset-level metrics computed from actual run outputs."""

    case_count: int
    answered_cases: int
    abstention_cases: int
    answer_point_coverage: float | None = None
    citation_precision: float | None = None
    citation_coverage: float | None = None
    retrieval_recall_at_k: float | None = None
    retrieval_precision_at_k: float | None = None
    abstention_accuracy: float = 0.0
    entity_precision: float | None = None
    entity_recall: float | None = None
    entity_f1: float | None = None
    relationship_precision: float | None = None
    relationship_recall: float | None = None
    relationship_f1: float | None = None
    latency_mean_ms: float | None = None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    latency_samples: int = 0
    k: int = 5


class EvalRunSummary(BaseModel):
    """A persisted evaluation run (summary)."""

    run_id: str
    dataset_version: str
    provider: str
    embedding_provider: str
    embedding_model: str
    model: str | None = None
    k: int
    sample_count: int
    created_at: str
    commit: str | None = None
    metrics: EvalMetrics
    notes: list[str] = Field(default_factory=list)


class EvalRunDetail(EvalRunSummary):
    """A persisted evaluation run with per-case results."""

    cases: list[EvalCaseResult] = Field(default_factory=list)


class EvalRunListResponse(BaseModel):
    """List of persisted runs."""

    total: int
    runs: list[EvalRunSummary] = Field(default_factory=list)
