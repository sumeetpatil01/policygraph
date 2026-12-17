"""System-level response schemas (health, status)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Basic liveness response."""

    status: Literal["ok"] = "ok"
    app: str = Field(description="Application name.")
    version: str = Field(description="Application version.")
    environment: str = Field(description="Deployment environment name.")


class ProviderStatus(BaseModel):
    """Secret-free description of configured model providers."""

    llm_provider: str
    llm_configured: bool
    llm_model: str | None = None
    embedding_provider: str
    embedding_model: str
    embedding_dimension: int


class StatusResponse(BaseModel):
    """Aggregate system status. Never contains secret values."""

    status: Literal["ok"] = "ok"
    version: str
    environment: str
    synthetic_data_only: bool = True
    document_count: int = 0
    chunk_count: int = 0
    vector_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    providers: ProviderStatus
    data_notice: str = (
        "All sample insurance data is fictional. PolicyGraph is a research/"
        "portfolio prototype, not a real insurance decision system."
    )
