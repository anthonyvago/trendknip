"""What stops the installation of an app update."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import activity, models
from trendknip import app as app_module
from trendknip.db import store
from trendknip.db.models import Clip, Job, Source, new_id
from trendknip.jobs.exports import exports
from trendknip.jobs.queue import _Active
from trendknip.publish.sender import sender
from trendknip.updates import ytdlp


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def busy(client: TestClient) -> bool:
    return client.get("/api/health").json()["busy"]


def add_job(status: str) -> Job:
    source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))
    return store.create_job(Job(id=new_id(), source_id=source.id, status=status))


def work(client: TestClient) -> list[str]:
    return client.get("/api/health").json()["work"]


def test_nothing_to_wait_for(client: TestClient) -> None:
    for status in ("done", "failed", "cancelled"):
        add_job(status)
    assert busy(client) is False
    assert work(client) == []


def test_an_analysis(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    job = add_job("queued")
    assert busy(client)
    assert work(client) == ["analysis"]
    store.update_job(job.id, status="running")
    assert not busy(client)  # left behind by a crash, not really running
    working = _Active(job, working=True)
    monkeypatch.setitem(activity.queue._active, job.id, working)
    assert busy(client)


def test_an_export(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()

    def render(*_: object) -> None:
        release.wait(10)
        raise OSError("not in this test")

    monkeypatch.setattr("trendknip.jobs.exports._render", render)
    monkeypatch.setattr(
        "trendknip.jobs.exports._order_for", lambda clip, _look: SimpleNamespace(clip=clip)
    )
    task = exports.submit(Clip(id="c", job_id="j", start_s=0, end_s=1))
    assert busy(client)
    release.set()
    assert task.ended.wait(10)
    assert not busy(client)


def test_a_publication(client: TestClient) -> None:
    sender.claim(["p"])
    assert busy(client)
    add_job("queued")
    assert work(client) == ["analysis", "post"]
    sender.release("p")
    assert work(client) == ["analysis"]


def test_a_model_download(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    download = models.Download(models.FACE_LANDMARKER)
    monkeypatch.setitem(models._downloads, "face_landmarker", download)
    assert busy(client)
    download.finished.set()
    assert not busy(client)


@pytest.mark.parametrize(
    ("state", "expected"),
    [("idle", False), ("checking", False), ("installing", True), ("testing", True)],
)
def test_an_update_of_yt_dlp(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, state: str, expected: bool
) -> None:
    monkeypatch.setattr(ytdlp, "_activity", state)
    assert busy(client) is expected
