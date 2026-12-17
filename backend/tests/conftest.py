"""Shared pytest fixtures.

Fixtures are deterministic and require no external services, so the suite runs
without any LLM/embedding provider credentials. Each test gets an isolated
temporary SQLite database, and the app's data directory is redirected to a temp
location so tests never touch the repository's runtime data.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

# Redirect runtime paths BEFORE settings/app are imported.
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="policygraph-test-"))
os.environ["DATA_DIR"] = str(_TMP_ROOT / "data")
os.environ["UPLOAD_DIR"] = str(_TMP_ROOT / "data" / "uploads")
os.environ["CHROMA_DIR"] = str(_TMP_ROOT / "data" / "chroma")
os.environ["DATABASE_URL"] = "sqlite:///" + (_TMP_ROOT / "data" / "policygraph.db").as_posix()
os.environ["EMBEDDING_PROVIDER"] = "hash"
os.environ["LLM_PROVIDER"] = "none"

from app.core.config import get_settings  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.services.embeddings import reset_embedding_provider  # noqa: E402
from app.services.vector_store import reset_vector_store_cache  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _isolate_chroma(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Point Chroma at a per-test temp dir and use the offline embedding provider."""
    settings = get_settings()
    monkeypatch.setattr(settings, "chroma_dir", tmp_path / "chroma", raising=False)
    reset_embedding_provider()
    reset_vector_store_cache()
    yield
    reset_embedding_provider()
    reset_vector_store_cache()


@pytest.fixture()
def engine(tmp_path: Path) -> Iterator[Engine]:
    """A fresh SQLite engine with all tables created."""
    from app.db import models  # noqa: F401  (register models on Base)

    url = "sqlite:///" + (tmp_path / "test.db").as_posix()
    test_engine = create_engine(
        url, connect_args={"check_same_thread": False}, future=True
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture()
def session_factory(engine: Engine) -> sessionmaker[Session]:
    """Session factory bound to the isolated test engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """A direct session for repository/service unit tests."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    """A FastAPI test client with the DB dependency pointed at the test DB."""
    from app.main import app
    from fastapi.testclient import TestClient

    def override_get_db() -> Iterator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

