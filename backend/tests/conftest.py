"""Shared pytest fixtures.

These fixtures are deterministic and require no external services, so the test
suite runs without any LLM/embedding provider credentials.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.core.config import get_settings
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture(scope="session", autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    """Ensure settings are re-read for the test session."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """A FastAPI test client bound to the application."""
    with TestClient(app) as test_client:
        yield test_client
