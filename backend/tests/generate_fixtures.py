"""A backend that is connected to an imitation of ComfyUI, and ways to follow what it makes."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fake_comfyui import FakeComfyUI
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip.generate import service
from trendknip.generate.service import generator


@pytest.fixture
def comfy() -> Iterator[FakeComfyUI]:
    with FakeComfyUI() as fake:
        yield fake


@pytest.fixture
def client(
    trendknip_home: Path, comfy: FakeComfyUI, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    monkeypatch.setattr(service, "POLL_S", 0.02)
    with make_client() as test_client:
        assert save_address(test_client, comfy.url) == 200
        generator.start()
        yield test_client


def save_address(client: TestClient, text: str) -> int:
    return client.put("/api/settings", json={"generate": {"comfyui_url": text}}).status_code


def create(client: TestClient, **changes: Any) -> str:
    wanted: dict[str, Any] = {"style_id": "modern", "prompt": "A red fox in the snow."}
    wanted |= {"ratio": "9:16", "seconds": 2} | changes
    response = client.post("/api/generate", json=wanted)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def state(client: TestClient, video: str) -> dict[str, Any]:
    return next(item for item in client.get("/api/generate").json() if item["id"] == video)


def until(condition: Callable[[], Any], limit_s: float = 15) -> Any:
    end = time.monotonic() + limit_s
    while time.monotonic() < end:
        if found := condition():
            return found
        time.sleep(0.01)
    raise AssertionError("This took too long.")


def until_status(client: TestClient, video: str, status: str) -> dict[str, Any]:
    until(lambda: state(client, video)["status"] == status)
    return state(client, video)


def finish(client: TestClient, comfy: FakeComfyUI, **changes: Any) -> dict[str, Any]:
    video = create(client, **changes)
    until(lambda: comfy.jobs)
    comfy.jobs[comfy.only_job()] = "completed"
    return until_status(client, video, "done")
