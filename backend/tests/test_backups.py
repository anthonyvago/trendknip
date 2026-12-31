"""What was deleted is gone from every file: the database, its log, and the backups.

Backups stay for months, and data from YouTube may stay for 30 days.
"""

from __future__ import annotations

import shutil
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fake_youtube import MUSIC_CHANNEL, OWN_CHANNEL, video, video_id
from helpers import make_client

from trendknip import db, paths, retention, rights
from trendknip.db import feed_store, rights_store, schema, store
from trendknip.db.feed_store import FeedQuery, FeedSource
from trendknip.db.migrations import discover
from trendknip.db.models import Source
from trendknip.discover.youtube import parse_video

NOW = datetime.now(UTC)
PROJECT_CHANNEL = b"Kanaal van het project"
NOTE = b"Notitie over toestemming"
FROM_YOUTUBE = [
    *(b"Geheime titel", b"Muziekkanaal", b"Eigen kanaal", b"i.ytimg.com"),
    PROJECT_CHANNEL,
]


@pytest.fixture
def filled(initialised_db: int) -> None:
    # Enough rows that deleting them leaves unused pages behind.
    videos = [
        parse_video(video(f"v{n}", NOW, title=f"Geheime titel {n} " + "x" * 80)) for n in range(200)
    ]
    ids = [v.video_id for v in videos]
    feed_store.save_list("popular", ids, videos, NOW)
    channel = FeedSource("channel", "Eigen kanaal", {"channel_id": OWN_CHANNEL})
    feed_store.add_source(channel, NOW)
    feed_store.save_list(channel.id, ids[:3], videos[:3], NOW, label="Eigen kanaal")
    feed_store.add_source(FeedSource("topic", "Mijn onderwerp", {"query": "AI"}), NOW)
    feed_store.set_mark(video_id("v1"), "saved", NOW)
    feed_store.hide_channel(MUSIC_CHANNEL, NOW)
    # A project that still waits for its file. Its title may stay, unlike the channel.
    details = video("project", NOW, title="Projecttitel", channel_title=PROJECT_CHANNEL.decode())
    maker = parse_video(details)
    feed_store.save_videos([maker], [], NOW)
    rights.source_for_video(maker.video_id, "permission", NOTE.decode())
    assert all(text in _live_bytes() for text in FROM_YOUTUBE)


@pytest.fixture
def upgrade(filled: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Start a newer version of the app, and return the backup it makes."""
    newer = [*schema.MIGRATIONS, "CREATE TABLE later (id TEXT);"]
    with monkeypatch.context() as patch:
        patch.setattr(schema, "MIGRATIONS", newer)
        patch.setattr(schema, "SCHEMA_VERSION", len(newer))
        db.init()
    (backup,) = paths.backups_dir().iterdir()
    yield backup


def _files_in_use() -> bytes:
    return b"".join(path.read_bytes() for path in paths.root().glob(f"{paths.DB_NAME}*"))


def _live_bytes() -> bytes:
    with db.connection() as conn:
        return b"\n".join(line.encode() for line in conn.iterdump())


def _rows(path: Path, query: str) -> list[tuple[object, ...]]:
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(query).fetchall()


def test_a_backup_has_no_data_from_youtube(upgrade: Path) -> None:
    content = upgrade.read_bytes()
    assert not [text for text in FROM_YOUTUBE if text in content]
    assert _rows(upgrade, "PRAGMA freelist_count") == [(0,)]
    # The database in use keeps its feed.
    assert feed_store.get_video(video_id("v1"))


def test_a_backup_keeps_the_choices_of_the_user(upgrade: Path) -> None:
    assert _rows(upgrade, "SELECT kind, label FROM feed_sources ORDER BY kind") == [
        ("channel", OWN_CHANNEL),
        ("popular", ""),
        ("topic", "Mijn onderwerp"),
    ]
    assert _rows(upgrade, "SELECT video_id, state FROM feed_marks") == [(video_id("v1"), "saved")]
    assert _rows(upgrade, "SELECT channel_id, channel_title FROM feed_hidden_channels") == [
        (MUSIC_CHANNEL, None)
    ]


def test_a_backup_can_be_put_back(upgrade: Path) -> None:
    assert _rows(upgrade, "PRAGMA integrity_check") == [("ok",)]
    assert _rows(upgrade, "PRAGMA user_version") == [(schema.SCHEMA_VERSION,)]
    db.reset_connections()
    for leftover in paths.db_path().parent.glob(paths.db_path().name + "*"):
        leftover.unlink()
    shutil.copy(upgrade, paths.db_path())

    assert db.init() == schema.SCHEMA_VERSION
    query = FeedQuery(as_of=NOW, default_region="NL")
    assert feed_store.feed(query, NOW, limit=10) == ([], 0)
    # Every source is due, so the feed fills itself again.
    assert {source.last_attempt_at for source in feed_store.list_sources()} == {None}
    with db.connection() as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_deleting_all_data_cleans_the_backups_too(upgrade: Path) -> None:
    # A backup from before backups were cleaned, one without a feed, and a broken one.
    folder = paths.backups_dir()
    with_feed = schema.MIGRATIONS.index(discover.SQL) + 1
    full, old, broken = (folder / f"trendknip-v{n}-20260101-000000.db" for n in (with_feed, 2, 1))
    with closing(sqlite3.connect(full)) as copy, db.connection() as conn:
        conn.backup(copy)
        copy.execute(f"PRAGMA user_version = {with_feed}")
        copy.commit()
    with closing(sqlite3.connect(old)) as conn:
        conn.executescript("".join(schema.MIGRATIONS[:2]) + "PRAGMA user_version = 2;")
    broken.write_bytes(b"Geheime titel" * 500)
    assert b"Geheime titel" in full.read_bytes()

    feed_store.delete_all(NOW)
    assert set(folder.iterdir()) == {upgrade, full, old}
    for backup in (upgrade, full, old):
        content = backup.read_bytes()
        assert not [text for text in (*FROM_YOUTUBE, OWN_CHANNEL.encode()) if text in content]
        assert _rows(backup, "PRAGMA integrity_check") == [("ok",)]
    assert _rows(upgrade, "SELECT title, duration_s FROM sources") == [("Projecttitel", 0)]
    for backup in (upgrade, full):
        assert _rows(backup, "SELECT count(*) FROM feed_marks") == [(0,)]
        assert ("Mijn onderwerp",) in _rows(backup, "SELECT label FROM feed_sources")


def test_deleting_all_data_also_empties_the_files_in_use(filled: None) -> None:
    """Deleted rows can linger in free pages and in the write-ahead log."""
    feed_store.delete_all(NOW)
    contents = _files_in_use()
    assert [text for text in FROM_YOUTUBE if text in contents] == []
    assert NOTE in contents


def test_expired_data_leaves_the_files_in_use(filled: None) -> None:
    feed_store.cleanup(NOW + timedelta(days=31))

    contents = _files_in_use()
    assert [text for text in FROM_YOUTUBE if text in contents] == []


def test_a_clean_up_without_work_writes_nothing(filled: None) -> None:
    log = paths.root() / f"{paths.DB_NAME}-wal"
    before = log.read_bytes()

    feed_store.cleanup(NOW)

    assert log.read_bytes() == before


def _project() -> Source | None:
    return rights_store.find_by_url(rights.video_url(video_id("project")))


class TestDeletingAProject:
    def delete(self) -> None:
        source = _project()
        assert source
        store.delete_source(source.id)

    def test_nothing_stays_readable(self, upgrade: Path) -> None:
        assert NOTE in _files_in_use()
        assert NOTE in upgrade.read_bytes()

        self.delete()

        assert NOTE not in _files_in_use()  # the title is still in the feed
        backup = upgrade.read_bytes()
        assert NOTE not in backup
        assert b"Projecttitel" not in backup
        assert _rows(upgrade, "PRAGMA integrity_check") == [("ok",)]
        assert ("Mijn onderwerp",) in _rows(upgrade, "SELECT label FROM feed_sources")

    def test_a_backup_without_the_project_is_not_touched(self, upgrade: Path) -> None:
        self.delete()
        source = store.create_source(Source(id="new", type="upload", path="x.mp4"))
        before = upgrade.stat().st_mtime_ns

        store.delete_source(source.id)

        assert upgrade.stat().st_mtime_ns == before

    def test_a_damaged_backup_does_not_stop_it(
        self, upgrade: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        upgrade.write_bytes(b"no database " * 500)

        def refuse(self: Path, missing_ok: bool = False) -> None:
            raise PermissionError("in use")

        with monkeypatch.context() as patch:
            patch.setattr(Path, "unlink", refuse)
            self.delete()

        assert _project() is None
        assert NOTE not in _files_in_use()

    def test_a_reader_delays_only_the_last_step(self, filled: None) -> None:
        with closing(sqlite3.connect(paths.db_path())) as reader:
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM sources").fetchone()
            begin = time.monotonic()

            self.delete()

            assert time.monotonic() - begin < 3
            assert _project() is None
            assert NOTE in _files_in_use()

        with make_client():
            assert NOTE not in _files_in_use()

    def test_closing_the_app_empties_the_log(self, filled: None) -> None:
        with make_client(), db.connection() as conn:
            conn.execute("DELETE FROM sources")

        assert NOTE not in _files_in_use()


def test_a_choice_that_led_to_nothing_also_leaves_every_file(upgrade: Path) -> None:
    retention.clean_up(NOW + timedelta(days=2))

    assert _project() is None
    assert NOTE not in _files_in_use()
    assert NOTE not in upgrade.read_bytes()


def test_names_the_newest_backup_an_older_version_can_read(upgrade: Path) -> None:
    for name in (f"trendknip-v{schema.SCHEMA_VERSION + 1}-20990101-000000.db", "note.txt"):
        (paths.backups_dir() / name).write_bytes(b"")
    with pytest.raises(db.NewerDataError):
        db.init()
    assert db.last_usable_backup() == upgrade


def test_there_may_be_no_backup(initialised_db: int) -> None:
    assert db.last_usable_backup() is None
