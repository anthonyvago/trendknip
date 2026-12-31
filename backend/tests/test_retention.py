"""Clean-up of source files and of YouTube details."""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from helpers import add_feed_video, make_client

from trendknip import app, config, paths, retention, rights
from trendknip import app as app_module
from trendknip.db import connection, feed_store, rights_store, store
from trendknip.db.models import Clip, Export, Job, Source, new_id

NOW = datetime(2027, 1, 31, tzinfo=UTC)


def days_before(days: float) -> str:
    return (NOW - timedelta(days=days)).isoformat(timespec="seconds")


def exported_source(*days_ago: int, status: str = "done", job_age: int = 100) -> Source:
    """A project from 100 days ago with one export per given age."""
    source_id = new_id()
    folder = paths.source_media_dir(source_id)
    folder.mkdir(parents=True)
    (folder / "source.mp4").write_bytes(b"video")
    source = store.create_source(
        Source(
            id=source_id,
            type="upload",
            path=str(folder / "source.mp4"),
            size_bytes=5,
            created_at=days_before(100),
            file_changed_at=days_before(100),
        )
    )
    (folder / "preview.mp4").write_bytes(b"copy")
    (folder / "thumbnail.jpg").write_bytes(b"still")
    job = store.create_job(
        Job(
            id=new_id(),
            source_id=source.id,
            status=status,
            created_at=days_before(100),
            finished_at=None if status in ("queued", "running") else days_before(job_age),
        )
    )
    work = paths.job_work_dir(job.id)
    work.mkdir(parents=True)
    (work / "audio.wav").write_bytes(b"sound")
    (work / "transcript.json").write_text("{}")
    clip = Clip(id=new_id(), job_id=job.id, start_s=0, end_s=20)
    store.replace_clips(job.id, [clip])
    for days in days_ago:
        store.create_export(
            Export(id=new_id(), clip_id=clip.id, path="x.mp4", created_at=days_before(days))
        )
    return source


def is_removed(source: Source) -> bool:
    removed = store.get_source(source.id).file_state == "removed"
    assert removed != Path(source.path).exists()
    return removed


@pytest.fixture(autouse=True)
def database(initialised_db: int) -> None: ...


def test_removes_the_media_after_the_period_and_keeps_the_project() -> None:
    source = exported_source(40, 15)
    (job,) = store.list_jobs_for_source(source.id)
    # What a finished clip was made with, and nobody can make again.
    made = {"crops/clip.json", "pauses.json", "voice/one.json", "voice/one.wav"}
    for name in made:
        file = paths.job_work_dir(job.id) / name
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(b"x")

    retention.clean_up(now=NOW)

    assert is_removed(source)
    job_id, work = job.id, paths.job_work_dir(job.id)
    left = {p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file()}
    assert left == {"transcript.json", *made}
    assert len(store.list_clips(job_id)) == 1
    assert store.list_exports(store.list_clips(job_id)[0].id)
    assert store.get_source(source.id).size_bytes == 0
    assert [p.name for p in paths.source_media_dir(source.id).iterdir()] == ["thumbnail.jpg"]


def test_counts_from_the_last_export() -> None:
    source = exported_source(40, 13)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


@pytest.mark.parametrize("status", ["done", "failed"])
def test_counts_from_the_last_analysis(status: str) -> None:
    source = exported_source(40, status=status, job_age=13)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


def test_a_file_that_was_chosen_again_gets_the_full_period(tmp_path: Path) -> None:
    source = exported_source(40)
    retention.clean_up(now=NOW)
    assert is_removed(source)

    Path(source.path).write_bytes(b"video")
    store.update_source(replace(source, file_changed_at=days_before(13)))
    retention.clean_up(now=NOW)
    assert not is_removed(source)

    retention.clean_up(now=NOW + timedelta(days=2))
    assert is_removed(source)


def test_a_file_in_use_is_tried_again_next_time(monkeypatch: pytest.MonkeyPatch) -> None:
    source = exported_source(40)
    real = Path.unlink

    def unlink(self: Path, *args: object, **kwargs: object) -> None:
        if self.name == "audio.wav":
            raise PermissionError("in use")
        real(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", unlink)
        retention.clean_up(now=NOW)
    assert not is_removed(source)

    retention.clean_up(now=NOW)
    assert is_removed(source)


def test_a_source_without_an_export_stays() -> None:
    source = exported_source()

    retention.clean_up(now=NOW)

    assert not is_removed(source)


@pytest.mark.parametrize("status", ["queued", "running"])
def test_not_while_a_job_needs_it(status: str) -> None:
    source = exported_source(40, status=status)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


def test_not_while_an_export_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    source = exported_source(40)
    monkeypatch.setattr(retention.exports, "is_busy_with", lambda source_id: True)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


@pytest.mark.parametrize(("days", "removed"), [(None, False), (60, False), (30, True)])
def test_the_period_is_a_setting(days: int | None, removed: bool) -> None:
    source = exported_source(40)
    settings = config.load()
    settings.imports.delete_sources_after_days = days
    config.save(settings)

    retention.clean_up(now=NOW)

    assert is_removed(source) == removed


def test_never_removes_a_file_outside_the_media_folder(tmp_path: Path) -> None:
    source = exported_source(40)
    outside = tmp_path / "mine.mp4"
    outside.write_bytes(b"mine")
    with connection() as conn:
        conn.execute("UPDATE sources SET path = ?", (str(outside),))

    retention.clean_up(now=NOW)

    assert outside.exists()
    assert store.get_source(source.id).file_state == "present"


def test_runs_when_the_app_starts() -> None:
    source = exported_source(40)
    with connection() as conn:
        for table in ("sources", "jobs", "exports"):
            conn.execute(f"UPDATE {table} SET created_at = '2020-01-01T00:00:00+00:00'")
        conn.execute("UPDATE jobs SET finished_at = created_at")
        conn.execute("UPDATE sources SET file_changed_at = created_at")

    with make_client() as client:
        assert client.get(f"/api/sources/{source.id}").json()["file_state"] == "removed"


def test_a_failing_step_does_not_keep_the_app_from_starting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise RuntimeError("broken")

    monkeypatch.setattr(app, "clean_up", fail)

    with make_client() as client:
        assert client.get("/api/health").status_code == 200


def test_the_period_has_a_maximum() -> None:
    with make_client() as client:
        response = client.put(
            "/api/settings", json={"imports": {"delete_sources_after_days": 1_000_000}}
        )

    assert response.status_code == 422


def test_youtube_details_disappear_with_the_feed_record() -> None:
    add_feed_video("abc-DEF_123", duration_s=600, title="A talk", license="creativeCommon")
    source = rights.source_for_video("abc-DEF_123", "creative_commons")

    feed_store.cleanup(datetime.now(UTC))
    assert store.get_source(source.id) == source

    feed_store.cleanup(datetime.now(UTC) + timedelta(days=31))

    kept = store.get_source(source.id)
    assert (kept.channel, kept.duration_s) == (None, 0)
    assert (kept.title, kept.url) == (source.title, source.url)
    assert "A talk" in rights_store.get(source.id).attribution


def test_forgets_a_choice_whose_analysis_never_started() -> None:
    def choose(video_id: str, days_ago: float) -> Source:
        add_feed_video(video_id)
        source = rights.source_for_video(video_id, "own")
        confirmed = rights_store.Rights("own", confirmed_at=days_before(days_ago))
        rights_store.save(source.id, confirmed)
        return source

    old, recent, analysed = (
        choose("aaaaaaaaaaa", 2),
        choose("bbbbbbbbbbb", 0.5),
        choose("c" * 11, 9),
    )
    store.create_job(Job(id=new_id(), source_id=analysed.id, status="failed"))

    retention.clean_up(now=NOW)

    assert store.get_source(old.id) is None
    assert store.get_source(recent.id) is not None
    assert store.get_source(analysed.id) is not None


def test_runs_every_day_too(monkeypatch: pytest.MonkeyPatch) -> None:
    ran = threading.Event()
    monkeypatch.setattr(app_module, "CLEAN_UP_EVERY_S", 0.05)
    with make_client():
        monkeypatch.setattr(app_module, "clean_up", ran.set)
        assert ran.wait(5)
