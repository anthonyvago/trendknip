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
import sqlite3
from datetime import UTC, datetime

from .. import paths
from .migrations import base, clips, crashes, exports, original_cut

#: Ordered migrations. Index + 1 is the resulting ``user_version``.
#: Append only.
MIGRATIONS: list[str] = [base.SQL, clips.SQL, exports.SQL, crashes.SQL, original_cut.SQL]

SCHEMA_VERSION = len(MIGRATIONS)

KEEP_BACKUPS = 5


def _backup(conn: sqlite3.Connection, version: int) -> None:
    """Copy the database before changing it (SPECIFICATION.md, chapter 11).

    Uses SQLite's own backup, because copying the file would miss what is still
    in the write-ahead log.
    """
    folder = paths.backups_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    with contextlib.closing(sqlite3.connect(folder / f"trendknip-v{version}-{stamp}.db")) as copy:
        conn.backup(copy)
    for old in sorted(folder.glob("trendknip-v*.db"), key=lambda p: p.stat().st_mtime)[
        :-KEEP_BACKUPS
    ]:
        old.unlink(missing_ok=True)


def migrate(conn: sqlite3.Connection) -> int:
    """Apply any outstanding migrations. Returns the resulting schema version."""
    current: int = conn.execute("PRAGMA user_version").fetchone()[0]

    if current > SCHEMA_VERSION:
        raise RuntimeError(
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
