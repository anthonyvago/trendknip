"""Removing what a crash or a failed removal left behind."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import make_client

from trendknip import app, paths
from trendknip.create.model import Creation, Plan
from trendknip.db import creation_store, store
from trendknip.db.models import Job, Source, new_id


def folder(parent: Path, name: str) -> Path:
    (parent / name).mkdir(parents=True)
    (parent / name / "file").write_text("x")
    return parent / name


def test_only_unknown_folders_of_the_app_disappear(
    initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = store.create_source(Source(id=new_id(), type="upload", path="x"))
    job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
    creation = creation_store.add(Creation(prompt="x", plan=Plan(subject="x")))
    outside = folder(tmp_path, "of the user")
    link = paths.media_dir() / new_id()
    link.symlink_to(outside, target_is_directory=True)
    loose = paths.media_dir() / new_id()
    loose.write_text("a file")
    kept = [
        folder(paths.media_dir(), source.id),
        folder(paths.work_dir(), job.id),
        folder(paths.creations_dir(), creation.id),
        folder(paths.media_dir(), "my holiday"),
        folder(paths.exports_dir(), new_id()),
        folder(paths.models_dir(), new_id()),
        outside,
        link,
        loose,
    ]
    gone = [
        folder(paths.media_dir(), new_id()),
        # The id of a job means nothing among the videos, and the other way around.
        folder(paths.media_dir(), job.id),
        folder(paths.work_dir(), source.id),
        folder(paths.creations_dir(), new_id()),
        folder(paths.media_dir(), "incoming-abc"),
    ]
    temporary = kept[0] / ".tmp-1234-preview.mp4"
    temporary.touch()

    monkeypatch.setenv(app.ENV_NO_WORKER, "1")
    with make_client():
        pass

    assert all(path.exists() for path in kept)
    assert (outside / "file").exists()
    assert not any(path.exists() for path in [*gone, temporary])
