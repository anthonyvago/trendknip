"""Videos that are made, or were made, from a text. Also the example pictures of a style."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field, fields
from typing import Any, Literal

from . import connection, empty_log, schema
from .models import JobStatus, new_id, utcnow


@dataclass(frozen=True)
class Generation:
    kind: Literal["video", "pictures"]
    style_id: str
    #: What the model is told about the style. Empty: the AI still has to write it.
    look: str
    #: The description, or for pictures the idea of the user.
    prompt: str
    ratio: Literal["9:16", "16:9", "1:1"]
    seconds: int
    quality: Literal["draft", "full"]
    seed: int
    status: JobStatus = "queued"
    server: str | None = None
    remote_id: str | None = None
    error_code: str | None = None
    source_id: str | None = None
    #: When the other computer began.
    started_at: str | None = None
    finished_at: str | None = None
    id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=utcnow)


_COLUMNS = [item.name for item in fields(Generation)]


def _from_row(row: sqlite3.Row) -> Generation:
    return Generation(**{column: row[column] for column in _COLUMNS})


def add(new: Generation) -> Generation:
    with connection() as conn:
        conn.execute(
            f"INSERT INTO generations ({', '.join(_COLUMNS)}) "  # noqa: S608 - fixed names
            f"VALUES ({', '.join('?' * len(_COLUMNS))})",
            [getattr(new, column) for column in _COLUMNS],
        )
    return new


def get(generation_id: str) -> Generation | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM generations WHERE id = ?", (generation_id,)).fetchone()
    return _from_row(row) if row else None


def list_all() -> list[Generation]:
    """Of both kinds, the newest first."""
    with connection() as conn:
        rows = conn.execute("SELECT * FROM generations ORDER BY created_at DESC, rowid DESC")
        return [_from_row(row) for row in rows]


def next_to_make() -> Generation | None:
    """One that was already sent goes first, and then the oldest."""
    with connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM generations WHERE status IN ('queued', 'running')
            ORDER BY status = 'queued', created_at, rowid LIMIT 1
            """
        ).fetchone()
    return _from_row(row) if row else None


def update(generation_id: str, **changes: Any) -> None:
    assert set(changes) <= set(_COLUMNS)
    with connection() as conn:
        conn.execute(
            f"UPDATE generations SET {', '.join(f'{name} = ?' for name in changes)} "  # noqa: S608
            "WHERE id = ?",
            [*changes.values(), generation_id],
        )


def delete(generation_id: str) -> None:
    """Also from the log and the backups: the description can be private."""
    with connection() as conn:
        conn.execute("DELETE FROM generations WHERE id = ?", (generation_id,))
    empty_log()
    schema.remove_generation_from_backups(generation_id)
