"""SQLite schema and migrations.

Migrations are driven by SQLite's ``user_version`` pragma: each entry in
:data:`MIGRATIONS` moves the database forward one version. Applying them is
idempotent, so :func:`migrate` runs safely on every startup.

We use raw ``sqlite3`` rather than an ORM. The schema is six small tables read
by one local process, so an ORM would add a dependency and a layer of
indirection without buying anything.
"""

from __future__ import annotations

import contextlib
import logging
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from .. import files, paths
from .migrations import base, clips, crashes, discover, exports, original_cut, publish, rights

log = logging.getLogger(__name__)

#: Ordered migrations. Index + 1 is the resulting ``user_version``.
#: Append only.
MIGRATIONS: list[str] = [
    base.SQL,
    clips.SQL,
    exports.SQL,
    crashes.SQL,
    discover.SQL,
    rights.SQL,
    publish.SQL,
    original_cut.SQL,
]

SCHEMA_VERSION = len(MIGRATIONS)

KEEP_BACKUPS = 5

#: Data that may not be kept for as long as a backup: the migration that made the
#: tables, and the statements that take the data out.
NOT_IN_BACKUPS: list[tuple[str, Iterable[str]]] = [(discover.SQL, discover.REMOVE_API_DATA)]


def _run(conn: sqlite3.Connection, migration: str, statements: Iterable[str]) -> None:
    """Run statements on a database that already has the tables of ``migration``."""
    version: int = conn.execute("PRAGMA user_version").fetchone()[0]
    if migration in MIGRATIONS[:version]:
        with conn:
            for statement in statements:
                conn.execute(statement)


def _backups() -> list[Path]:
    """All backups, oldest first."""
    return sorted(paths.backups_dir().glob("trendknip-v*.db"), key=lambda p: p.stat().st_mtime)


def _backup(conn: sqlite3.Connection, version: int) -> None:
    """Copy the database before changing it (SPECIFICATION.md, chapter 11).

    Uses SQLite's own backup, because copying the file would miss what is still
    in the write-ahead log. The copy is cleaned in memory, so what may not be
    kept never reaches the disk, not even in an unused part of the file.
    """
    folder = paths.backups_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = folder / f"trendknip-v{version}-{stamp}.db"
    unfinished = folder / "unfinished.tmp"
    unfinished.unlink(missing_ok=True)
    with contextlib.closing(sqlite3.connect(":memory:")) as copy:
        conn.backup(copy)
        for migration, statements in NOT_IN_BACKUPS:
            _run(copy, migration, statements)
        copy.execute("VACUUM INTO ?", (str(unfinished),))
    files.replace(unfinished, target)
    for old in _backups()[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)


def change_backups(migration: str, statements: Iterable[str]) -> None:
    """Remove data from the existing backups as well, when the user asks for that.

    A backup that cannot be cleaned is deleted: the request of the user comes first.
    """
    for path in _backups():
        try:
            with contextlib.closing(sqlite3.connect(path)) as conn:
                _run(conn, migration, statements)
                conn.execute("VACUUM")
        except sqlite3.Error as exc:
            log.warning("Deleted a backup that could not be cleaned (%s).", type(exc).__name__)
            path.unlink(missing_ok=True)


class NewerDataError(RuntimeError):
    """A newer TrendKnip has changed the database. This one cannot read it."""


def last_usable_backup() -> Path | None:
    """The newest backup this version can read, for someone who went back to it."""
    readable = {f"trendknip-v{version}-" for version in range(1, SCHEMA_VERSION + 1)}
    usable = [path for path in _backups() if path.name.startswith(tuple(readable))]
    return usable[-1] if usable else None


def migrate(conn: sqlite3.Connection) -> int:
    """Apply any outstanding migrations. Returns the resulting schema version."""
    current: int = conn.execute("PRAGMA user_version").fetchone()[0]

    if current > SCHEMA_VERSION:
        raise NewerDataError(
            f"Database schema version {current} is newer than this TrendKnip "
            f"build supports ({SCHEMA_VERSION}). Update TrendKnip."
        )
    if 0 < current < SCHEMA_VERSION:
        _backup(conn, current)

    for version in range(current, SCHEMA_VERSION):
        # One script with its own transaction: executescript() commits whatever is
        # open, so a surrounding `with conn` would not make this atomic.
        try:
            conn.executescript(
                f"BEGIN;\n{MIGRATIONS[version]}\nPRAGMA user_version = {version + 1};\nCOMMIT;"
            )
        except sqlite3.Error:
            if conn.in_transaction:
                conn.rollback()
            raise

    return SCHEMA_VERSION
