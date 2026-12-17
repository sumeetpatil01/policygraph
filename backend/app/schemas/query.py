"""Query, filter, and vector-search schemas."""

from __future__ import annotations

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
