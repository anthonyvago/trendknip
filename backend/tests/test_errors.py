"""Every error has the shape the interface understands."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip.db import store
from trendknip.security import APP_ORIGINS

ORIGIN = {"Origin": APP_ORIGINS[0]}


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def test_a_crash_is_readable_for_the_interface(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr(store, "list_sources", broken)

    with caplog.at_level(logging.ERROR):
        response = client.get("/api/sources", headers=ORIGIN)

    assert response.status_code == 500
    assert response.json() == {"detail": {"code": "internal", "message": "Unexpected error."}}
    # Without this header the webview hides the answer from the interface.
    assert response.headers["access-control-allow-origin"] == ORIGIN["Origin"]
    assert "secret detail" in caplog.text


def test_unknown_address(client: TestClient) -> None:
    response = client.get("/api/nope", headers=ORIGIN)

    assert (response.status_code, response.json()["detail"]["code"]) == (404, "not_found")


def test_wrong_method(client: TestClient) -> None:
    response = client.delete("/api/sources")

    assert (response.status_code, response.json()["detail"]["code"]) == (405, "invalid_request")
    assert response.headers["allow"].startswith("GET")


def test_wrong_input_names_the_place_and_not_the_value(client: TestClient) -> None:
    response = client.patch("/api/clips/x", json={"title": ["SECRET"], "ratio": "4:3"})

    detail = response.json()["detail"]
    assert (response.status_code, detail["code"]) == (422, "invalid_request")
    assert sorted(detail["fields"]) == ["ratio", "title"]
    assert "SECRET" not in response.text
