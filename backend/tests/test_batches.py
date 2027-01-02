"""Exporting every approved clip of a project at once."""

from __future__ import annotations

import itertools
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import disk, paths
from trendknip.db import store
from trendknip.db.models import Clip, Export, Framing, Job, Source, new_id
from trendknip.jobs import batches
from trendknip.jobs import exports as export_jobs
from trendknip.pipeline import editing, ffmpeg
from trendknip.pipeline.brand_layout import LogoLook
from trendknip.pipeline.branding import Logo
from trendknip.pipeline.captions import get_style
from trendknip.pipeline.export import ExportError
from trendknip.pipeline.pauses import Found, Pause
from trendknip.pipeline.transcript import Transcript, Word


class Renderer:
    """Stands in for ffmpeg. A clip whose title has "fails" fails."""

    def __init__(self) -> None:
        self.hold = threading.Event()
        self.hold.set()
        self.rendered: list[str] = []

    def __call__(self, task: export_jobs.ExportTask, _work_dir: Path) -> Export:
        clip, edit = task.order.clip, task.order.edit
        while not self.hold.wait(0.01):
            if task.cancel_requested.is_set():
                raise ffmpeg.Cancelled("Cancelled.")
        self.rendered.append(clip.id)
        if "fails" in clip.title:
            raise ExportError("export_failed", "broken")
        path = paths.exports_dir() / f"{new_id()}.mp4"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"video")
        mark = export_jobs.fingerprint(
            clip,
            edit,
            get_style(edit.caption_style),
            task.order.settings.loudness_lufs,
            task.order.branding,
        )
        return store.create_export(Export(new_id(), clip.id, str(path), fingerprint=mark))


@pytest.fixture
def render(monkeypatch: pytest.MonkeyPatch) -> Renderer:
    renderer = Renderer()
    monkeypatch.setattr(export_jobs, "_render", renderer)
    return renderer


@pytest.fixture
def client(
    trendknip_home: Path, render: Renderer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client
        render.hold.set()


@pytest.fixture
def project(client: TestClient, tmp_path: Path) -> str:
    """Four approved clips, one of which cannot be rendered, and two others."""
    video = tmp_path / "video.mp4"
    video.write_bytes(b"video")
    source = store.create_source(Source(id=new_id(), type="upload", path=str(video)))
    job = store.create_job(Job(id="job", source_id=source.id, status="done"))
    Transcript(words=[Word("een", 0, 1), Word("twee", 8, 10)]).save(editing.transcript_file(job.id))
    kinds = {"a": "kept", "b": "kept", "c": "kept", "d": "kept", "e": "candidate", "f": "discarded"}
    store.replace_clips(
        job.id,
        [
            Clip(id=name, job_id=job.id, start_s=0, end_s=10, rank=rank, status=status)
            for rank, (name, status) in enumerate(kinds.items())
        ],
    )
    store.update_clip("b", title="fails")
    for name in kinds:
        edit = editing.edit_for(store.get_clip(name), job)
        edit.framing = Framing("center")
        store.upsert_clip_edit(edit)
    return job.id


def start(client: TestClient, job_id: str) -> dict[str, Any]:
    response = client.post(f"/api/jobs/{job_id}/export")
    assert response.status_code == 202, response.text
    return response.json()


def finish(client: TestClient) -> dict[str, str]:
    for _ in range(500):
        tasks = client.get("/api/exports/tasks").json()
        if all(task["status"] not in ("queued", "running") for task in tasks):
            return {task["clip_id"]: task["status"] for task in tasks}
        time.sleep(0.02)
    raise AssertionError("the exports did not end")


def test_one_failure_does_not_stop_the_rest(client: TestClient, project: str) -> None:
    started = start(client, project)
    assert [task["clip_id"] for task in started["tasks"]] == ["a", "b", "c", "d"]
    assert len({task["batch"] for task in started["tasks"]}) == 1
    assert started["skipped"] == 0
    assert finish(client) == {"a": "done", "b": "failed", "c": "done", "d": "done"}


def test_skips_what_is_current(client: TestClient, project: str, render: Renderer) -> None:
    start(client, project)
    finish(client)
    client.patch("/api/clips/c", json={"caption_position": 0.5})
    Path(store.list_exports("d")[0].path).unlink()
    render.rendered.clear()

    started = start(client, project)
    finish(client)

    # The failed one, the changed one, and the one whose file is gone.
    assert render.rendered == ["b", "c", "d"]
    assert started["skipped"] == 1


def test_cancel_everything(client: TestClient, project: str, render: Renderer) -> None:
    render.hold.clear()
    batch = start(client, project)["tasks"][0]["batch"]
    assert client.post(f"/api/exports/batches/{batch}/cancel").status_code == 200
    assert set(finish(client).values()) == {"cancelled"}
    assert render.rendered == []


def test_checks_the_space_for_all_of_them(
    client: TestClient, project: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    one = batches.expected_bytes(10)
    # Enough for three clips, so a check per clip would start.
    monkeypatch.setattr(
        disk.shutil, "disk_usage", lambda _: SimpleNamespace(free=disk.RESERVE_BYTES + 3 * one)
    )
    response = client.post(f"/api/jobs/{project}/export")
    assert response.status_code == 507
    detail = response.json()["detail"]
    assert detail["code"] == "batch_disk_full"
    assert (detail["needed_bytes"], detail["free_bytes"]) == (
        disk.RESERVE_BYTES + 5 * one,
        disk.RESERVE_BYTES + 3 * one,
    )
    assert client.get("/api/exports/tasks").json() == []


def test_unknown_project(client: TestClient) -> None:
    assert client.post("/api/jobs/nope/export").json()["detail"]["code"] == "job_not_found"


def test_a_long_batch_keeps_counting(
    client: TestClient, project: str, render: Renderer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finished exports are forgotten after a while, but not those of a running batch."""
    monkeypatch.setattr(export_jobs, "KEEP_FINISHED", 1)
    render.hold.clear()
    batch = start(client, project)["tasks"][0]["batch"]
    first, second, *_ = export_jobs.exports.tasks()
    export_jobs.exports.cancel(first.id)
    export_jobs.exports.cancel(second.id)
    assert first.ended.wait(10)
    assert client.post("/api/clips/e/export").status_code == 202
    tasks = client.get("/api/exports/tasks").json()
    assert len([task for task in tasks if task["batch"] == batch]) == 4


def test_the_space_counts_without_the_pauses(
    client: TestClient, project: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pause = Pause(start_s=2, end_s=7, word=1, long=True)
    monkeypatch.setattr("trendknip.pipeline.pauses.of_job", lambda _job: Found((pause,)))
    free = disk.RESERVE_BYTES + batches.expected_bytes(26)
    monkeypatch.setattr(disk.shutil, "disk_usage", lambda _: SimpleNamespace(free=free))
    # Four clips of ten seconds, and one more in the work folder.
    assert client.post(f"/api/jobs/{project}/export").status_code == 507
    for clip in "abcd":
        change = {"start_word": 0, "end_word": 1, "pauses": "all"}
        assert client.patch(f"/api/clips/{clip}", json=change).status_code == 200
    # Now each takes about five seconds.
    assert client.post(f"/api/jobs/{project}/export").status_code == 202


def test_pauses_logo_and_title_make_an_export_outdated(
    client: TestClient, project: str, render: Renderer, monkeypatch: pytest.MonkeyPatch
) -> None:
    logo = Logo("1" * 32, LogoLook(10, 10, 0.2, 0.02, "top-left"), 1.0, b"png")
    monkeypatch.setattr(export_jobs, "_logo", lambda _settings: logo)
    pause = Pause(start_s=2, end_s=7, word=1, long=True)
    monkeypatch.setattr("trendknip.pipeline.pauses.of_job", lambda _job: Found((pause,)))
    client.patch("/api/clips/a", json={"start_word": 0, "end_word": 1})
    start(client, project)
    finish(client)
    changes: dict[str, dict[str, Any]] = {
        "a": {"pauses": "all"},
        "c": {"logo": False},
        "d": {"title_card": {"show": "start", "text": "Kijk"}},
    }
    for clip, change in changes.items():
        render.rendered.clear()
        assert client.patch(f"/api/clips/{clip}", json=change).status_code == 200
        start(client, project)
        finish(client)
        assert render.rendered == sorted({"b", clip})  # "b" always fails


def test_a_whole_batch_gets_the_logo_of_one_moment(
    client: TestClient, project: str, render: Renderer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Choosing another logo while the clips are being queued must not split the batch."""
    look = LogoLook(10, 10, 0.2, 0.02, "top-left")
    names = itertools.count(1)
    monkeypatch.setattr(
        export_jobs, "_logo", lambda _settings: Logo(f"{next(names):032}", look, 1.0, b"png")
    )
    render.hold.clear()
    start(client, project)
    logos = [task.order.branding.logo for task in export_jobs.exports.tasks()]
    assert len(logos) == 4
    assert len({logo.id for logo in logos if logo}) == 1


def test_the_latest_of_two_exports_in_one_second(client: TestClient, project: str) -> None:
    for name in ("first", "second"):
        store.create_export(Export(name, "a", f"/{name}.mp4", created_at="2026-01-01T00:00:00"))
    assert [export.id for export in store.list_exports("a")] == ["second", "first"]


@pytest.mark.parametrize("post_first", [True, False])
def test_cancelling_a_batch_leaves_the_export_of_a_post(
    client: TestClient, project: str, render: Renderer, post_first: bool
) -> None:
    render.hold.clear()
    clip = store.get_clip("c")
    assert clip
    queue = export_jobs.exports
    if post_first:
        waited = queue.submit(clip, for_post=True)
        batch = start(client, project)["tasks"][0]["batch"]
    else:
        batch = start(client, project)["tasks"][0]["batch"]
        waited = queue.submit(clip, for_post=True)
    assert waited.batch == batch

    client.post(f"/api/exports/batches/{batch}/cancel")
    assert (waited.batch, waited.for_post) == (None, True)
    first = next(task for task in queue.tasks() if task.order.clip.id == "a")
    assert first.ended.wait(10)
    render.hold.set()
    assert finish(client) == {"a": "cancelled", "b": "cancelled", "c": "done", "d": "cancelled"}


def test_a_post_does_not_join_an_export_that_is_being_cancelled(
    client: TestClient, project: str, render: Renderer
) -> None:
    render.hold.clear()
    clip = store.get_clip("a")
    assert clip
    old = export_jobs.exports.submit(clip)
    old.cancel_requested.set()
    new = export_jobs.exports.submit(clip, for_post=True)
    assert old.ended.wait(10)
    render.hold.set()
    assert new.ended.wait(10)
    assert new.status == "done"
