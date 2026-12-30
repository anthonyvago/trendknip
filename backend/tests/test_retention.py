"""Clean-up of source files and of YouTube details."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from helpers import add_feed_video, make_client

from trendknip import config, paths, retention, rights
from trendknip.db import connection, rights_store, store
from trendknip.db.models import Clip, Export, Job, Source, new_id

NOW = datetime(2027, 1, 31, tzinfo=UTC)


def exported_source(*days_ago: int, status: str = "done") -> Source:
    """A finished project with one export per given age."""
    source_id = new_id()
    folder = paths.source_media_dir(source_id)
    folder.mkdir(parents=True)
    (folder / "source.mp4").write_bytes(b"video")
    source = store.create_source(
        Source(id=source_id, type="upload", path=str(folder / "source.mp4"), size_bytes=5)
    )
    job = store.create_job(Job(id=new_id(), source_id=source.id, status=status))
    work = paths.job_work_dir(job.id)
    work.mkdir(parents=True)
    (work / "audio.wav").write_bytes(b"sound")
    (work / "transcript.json").write_text("{}")
    clip = Clip(id=new_id(), job_id=job.id, start_s=0, end_s=20)
    store.replace_clips(job.id, [clip])
    for days in days_ago:
        moment = (NOW - timedelta(days=days)).isoformat(timespec="seconds")
        store.create_export(Export(id=new_id(), clip_id=clip.id, path="x.mp4", created_at=moment))
    return source


def is_removed(source: Source) -> bool:
    removed = store.get_source(source.id).file_state == "removed"
    assert removed != Path(source.path).exists()
    return removed


@pytest.fixture(autouse=True)
def database(initialised_db: int) -> None: ...


def test_removes_the_media_after_the_period_and_keeps_the_project() -> None:
    source = exported_source(40, 15)

    retention.clean_up(now=NOW)

    assert is_removed(source)
    (job_id,) = rights_store.list_job_ids(source.id)
    assert [p.name for p in paths.job_work_dir(job_id).iterdir()] == ["transcript.json"]
    assert len(store.list_clips(job_id)) == 1
    assert store.list_exports(store.list_clips(job_id)[0].id)
    assert store.get_source(source.id).size_bytes == 0


def test_counts_from_the_last_export() -> None:
    source = exported_source(40, 13)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


def test_a_source_without_an_export_stays() -> None:
    source = exported_source()

    retention.clean_up(now=NOW)

    assert not is_removed(source)


@pytest.mark.parametrize("status", ["queued", "running"])
def test_not_while_a_job_needs_it(status: str) -> None:
    source = exported_source(40, status=status)

    retention.clean_up(now=NOW)

    assert not is_removed(source)


def test_not_while_an_export_runs() -> None:
    source = exported_source(40)

    retention.clean_up(exporting={source.id}, now=NOW)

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
    source = exported_source()
    (job_id,) = rights_store.list_job_ids(source.id)
    clip_id = store.list_clips(job_id)[0].id
    store.create_export(
        Export(id=new_id(), clip_id=clip_id, path="x.mp4", created_at="2020-01-01T00:00:00+00:00")
    )

    with make_client() as client:
        assert client.get(f"/api/sources/{source.id}").json()["file_state"] == "removed"


def test_youtube_details_disappear_with_the_feed_record() -> None:
    add_feed_video("abc-DEF_123", duration_s=600, title="A talk", license="creativeCommon")
    source = rights.source_for_video("abc-DEF_123", "creative_commons")

    retention.clean_up()
    assert store.get_source(source.id) == source

    with connection() as conn:
        conn.execute("DELETE FROM feed_videos")
    retention.clean_up()

    kept = store.get_source(source.id)
    assert (kept.channel, kept.duration_s) == (None, 0)
    assert (kept.title, kept.url) == (source.title, source.url)
    assert "A talk" in rights_store.get(source.id).attribution
