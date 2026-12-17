"""Application configuration.

All configuration is read from environment variables (optionally via a local
``.env`` file). No secrets are ever hardcoded here, and no secret value is
logged or returned to clients.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root = two levels up from this file (backend/app/core/config.py).
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Strongly typed application settings.

    Field names map to environment variables case-insensitively, e.g.
    ``llm_provider`` reads ``LLM_PROVIDER``.
    """

    model_config = SettingsConfigDict(
        env_file=(".env",),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---
    app_name: str = "PolicyGraph"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- LLM provider (optional) ---
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_max_output_tokens: int = 1024

    # --- Embeddings ---
    embedding_provider: str = "auto"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    embedding_timeout_seconds: float = 30.0
    embedding_api_key: str = ""
    embedding_base_url: str = ""

    # --- Storage paths ---
    data_dir: Path = Field(default=Path("./data"))
    upload_dir: Path = Field(default=Path("./data/uploads"))
    chroma_dir: Path = Field(default=Path("./data/chroma"))
    database_url: str = "sqlite:///./data/policygraph.db"

    # --- Ingestion limits ---
    max_upload_mb: int = 10
    chunk_size: int = 800
    chunk_overlap: int = 120

    # --- Retrieval / graph bounds ---
    default_top_k: int = 5
    max_top_k: int = 20
    max_graph_hops: int = 3
    min_evidence_score: float = 0.2

    # ------------------------------------------------------------------ #
    # Derived helpers
    # ------------------------------------------------------------------ #
    @property
    def max_upload_bytes(self) -> int:
        """Maximum accepted upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS origins parsed into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def resolve_path(self, path: Path) -> Path:
        """Resolve a possibly relative path against the repository root."""
        return path if path.is_absolute() else (REPO_ROOT / path).resolve()

    @property
    def data_path(self) -> Path:
        return self.resolve_path(self.data_dir)

    @property
    def upload_path(self) -> Path:
        return self.resolve_path(self.upload_dir)

    @property
    def chroma_path(self) -> Path:
        return self.resolve_path(self.chroma_dir)

    @property
    def resolved_database_url(self) -> str:
        """Return ``database_url`` with relative SQLite paths anchored at repo root.

        This keeps the database location consistent whether the app is started
        from the repository root or from ``backend/``.
        """
        url = self.database_url
        prefix = "sqlite:///"
        if url.startswith(prefix):
            raw = url[len(prefix) :]
            if raw and raw != ":memory:":
                path = Path(raw)
                if not path.is_absolute():
                    path = (REPO_ROOT / path).resolve()
                return f"{prefix}{path.as_posix()}"
        return url

    # ------------------------------------------------------------------ #
    # Provider status (never exposes secret values)
    # ------------------------------------------------------------------ #
    @property
    def llm_configured(self) -> bool:
        """Whether a real (non-mock) LLM provider is configured."""
        provider = (self.llm_provider or "none").strip().lower()
        if provider in {"", "none", "mock"}:
            return False
        return bool(self.llm_api_key.strip())

    def provider_status(self) -> dict[str, object]:
        """Return a secret-free summary of configured providers."""
        provider = (self.llm_provider or "none").strip().lower()
        return {
            "llm_provider": provider,
            "llm_configured": self.llm_configured,
            "llm_model": self.llm_model if self.llm_configured else None,
            "embedding_provider": (self.embedding_provider or "local").strip().lower(),
            "embedding_model": self.embedding_model,
            "embedding_dimension": self.embedding_dimension,
        }

    def ensure_directories(self) -> None:
        """Create local storage directories if they do not yet exist."""
        for path in (self.data_path, self.upload_path, self.chroma_path):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
