"""Shared test helpers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from trendknip.app import create_app
from trendknip.security import TOKEN_HEADER, Security

TOKEN = "test-token-0123456789"


def make_client(*, authenticated: bool = True) -> TestClient:
    """A client that talks to the app the way the desktop shell does."""
    return TestClient(
        create_app(Security(TOKEN)),
        base_url="http://127.0.0.1:8000",
        headers={TOKEN_HEADER: TOKEN} if authenticated else {},
    )
