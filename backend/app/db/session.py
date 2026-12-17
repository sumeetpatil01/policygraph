"""Database engine, session factory, and FastAPI dependency.

SQLite is used by default. The engine can be reset for tests so each test
module can point at an isolated temporary database.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def _create_engine(url: str) -> Engine:
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        # Allow the connection to be used across threads (FastAPI test client).
        connect_args["check_same_thread"] = False
    return create_engine(url, echo=False, future=True, connect_args=connect_args)


def get_engine() -> Engine:
    """Return the process-wide engine, creating it on first use."""
    global _ENGINE
    if _ENGINE is None:
        settings = get_settings()
        settings.ensure_directories()
        _ENGINE = _create_engine(settings.resolved_database_url)
    return _ENGINE


def get_session_factory() -> sessionmaker[Session]:
    """Return the process-wide session factory."""
    global _SESSION_FACTORY
    if _SESSION_FACTORY is None:
        _SESSION_FACTORY = sessionmaker(
            bind=get_engine(), autoflush=False, expire_on_commit=False
        )
    return _SESSION_FACTORY


def init_db(engine: Engine | None = None) -> None:
    """Create all tables. Imports models so they are registered on Base."""
    from app.db import models  # noqa: F401  (register models)

    Base.metadata.create_all(bind=engine or get_engine())


def reset_engine(engine: Engine | None = None) -> None:
    """Reset the cached engine/session factory (used by tests)."""
    global _ENGINE, _SESSION_FACTORY
    _ENGINE = engine
    _SESSION_FACTORY = None


def get_db() -> Iterator[Session]:
    """FastAPI dependency that yields a scoped session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
