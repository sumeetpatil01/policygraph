"""Query, filter, vector-search, and answer schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class QueryFilters(BaseModel):
    """Optional filters applied during retrieval."""

    document_type: str | None = None
    policy_id: str | None = None


class SearchRequest(BaseModel):
    """A diagnostics vector-search request."""

    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=50)
    filters: QueryFilters = Field(default_factory=QueryFilters)


class SearchHit(BaseModel):
    """A single search hit with provenance and a short preview."""

    chunk_id: str
    document_id: str
    page_number: int | None = None
    chunk_index: int
    source_name: str
    doc_type: str | None = None
    policy_id: str | None = None
    score: float
    text_preview: str


class SearchResponse(BaseModel):
    """Vector-search diagnostics response."""

    query: str
    top_k: int
    count: int
    hits: list[SearchHit]
    embedding_provider: str
    embedding_dimension: int
    notice: str = (
        "Scores are cosine similarities returned for diagnostics and are NOT "
        "calibrated confidence values."
    )


# --------------------------------------------------------------------------- #
# Grounded answer schemas
# --------------------------------------------------------------------------- #
class Citation(BaseModel):
    """A citation that MUST correspond to a retrieved evidence chunk."""

    document_id: str
    filename: str
    page_number: int | None = None
    chunk_id: str
    quoted_support: str | None = None


class EvidenceItem(BaseModel):
    """An evidence chunk returned for transparency/diagnostics."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None = None
    doc_type: str | None = None
    policy_id: str | None = None
    score: float
    origin: Literal["vector", "graph"] = "vector"
    text_preview: str = ""


class GraphFact(BaseModel):
    """A graph fact used while answering, with provenance."""

    fact: str
    relationship_type: str | None = None
    source_document_id: str | None = None


class RetrievalDiagnostics(BaseModel):
    """Diagnostics describing how evidence was assembled."""

    vector_candidates: int = 0
    graph_facts: int = 0
    detected_entity_ids: dict[str, list[str]] = Field(default_factory=dict)
    used_weights: dict[str, float] = Field(default_factory=dict)


class QueryRequest(BaseModel):
    """A grounded-answer request."""

    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=50)
    filters: QueryFilters = Field(default_factory=QueryFilters)


class AnswerResponse(BaseModel):
    """A grounded answer with verified citations or an honest abstention."""

    answer: str
    status: Literal["answered", "insufficient_evidence", "needs_clarification"]
    citations: list[Citation] = Field(default_factory=list)
    graph_facts_used: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    request_id: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    graph_fact_details: list[GraphFact] = Field(default_factory=list)
    retrieval: RetrievalDiagnostics = Field(default_factory=RetrievalDiagnostics)
    provider_configured: bool = False
