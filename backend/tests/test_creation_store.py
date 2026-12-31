"""Storing videos from a prompt."""

from __future__ import annotations

import sqlite3

import pytest

from trendknip.create.model import Cost, Creation, Picture, Plan, Scene, Story, Video
from trendknip.db import connection, creation_store, rights_store, schema, store
from trendknip.db.migrations import creations
from trendknip.db.models import Job, Source, new_id
from trendknip.db.rights_store import Rights


def make(count: int = 2) -> Creation:
    creation = Creation(prompt="2 stories", plan=Plan(subject="stories", count=count))
    creation.videos = [
        Video(creation_id=creation.id, position=number) for number in range(1, count + 1)
    ]
    return creation_store.add(creation)


def test_everything_comes_back(initialised_db: int) -> None:
    creation = make()
    assert creation_store.get(creation.id) == creation
    picture = Picture(source="drawn", ref="7", kind="video", credit="x", file="a.mp4")
    story = Story(title="T", hero="Lina", scenes=[Scene(text="One.", picture=picture, start_s=0)])

    creation_store.update_video(
        creation.videos[1].id, story=story, status="working", step="voice", step_of=3, outdated=True
    )
    creation_store.update(creation.id, status="asks", cost=Cost(currency="USD", amount=0.4))

    found = creation_store.get(creation.id)
    assert found
    assert found.cost and found.cost.amount == 0.4
    video = found.videos[1]
    assert (video.story, video.step, video.outdated) == (story, "voice", True)
    assert creation_store.get_video(video.id) == video
    creation_store.update(creation.id, cost=None)
    assert creation_store.list_all()[0].cost is None

    creation_store.delete(creation.id)
    assert creation_store.get_video(video.id) is None


def test_no_other_field_can_be_changed(initialised_db: int) -> None:
    with pytest.raises(ValueError, match="Unknown"):
        creation_store.update_video("x", **{"id = 1; --": 2})


def test_a_deleted_project_leaves_the_stories(initialised_db: int) -> None:
    creation = make()
    source = store.create_source(Source(id=new_id(), type="upload", path="x"))
    job = store.create_job(Job(id=new_id(), source_id=source.id))
    rights_store.save(source.id, Rights("made"))
    creation_store.update(creation.id, job_id=job.id)

    store.delete_source(source.id)

    found = creation_store.get(creation.id)
    assert found and found.job_id is None


def test_existing_rights_survive_the_step(tmp_path) -> None:
    conn = sqlite3.connect(tmp_path / "x.db")
    conn.execute("PRAGMA foreign_keys = ON")
    before = schema.MIGRATIONS[: schema.MIGRATIONS.index(creations.SQL)]
    for step in before:
        conn.executescript(step)
    conn.execute(
        "INSERT INTO sources (id, type, path, created_at) VALUES ('a', 'upload', 'x', 'now')"
    )
    row = ("a", "permission", "by mail", None, "now", '["voice"]')
    conn.execute(
        "INSERT INTO source_rights"
        " (source_id, basis, note, attribution, confirmed_at, contribution)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        row,
    )

    conn.executescript(creations.SQL)

    assert conn.execute(
        "SELECT source_id, basis, note, attribution, confirmed_at, contribution FROM source_rights"
    ).fetchall() == [row]
    conn.execute("DELETE FROM sources")
    assert not conn.execute("SELECT * FROM source_rights").fetchall()


def test_the_tables_are_there(initialised_db: int) -> None:
    with connection() as conn:
        conn.execute("SELECT outdated FROM creation_videos")
