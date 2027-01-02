"""Styles for videos that the user made."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any, Literal

from . import connection, empty_log, schema
from .models import new_id, utcnow

WrittenBy = Literal["ai", "user", "failed"]


@dataclass(frozen=True)
class OwnStyle:
    name: str
    #: What the user typed.
    idea: str
    #: What the model is told. Empty as long as the AI still has to answer.
    look: str = ""
    #: "failed": the AI did not answer, so these are the words of the user.
    written_by: WrittenBy = "ai"
    id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=utcnow)


def _from_row(row: sqlite3.Row) -> OwnStyle:
    return OwnStyle(**dict(row))


def add(style: OwnStyle) -> OwnStyle:
    with connection() as conn:
        conn.execute(
            "INSERT INTO video_styles (id, name, idea, look, written_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (style.id, style.name, style.idea, style.look, style.written_by, style.created_at),
        )
    return style


def get(style_id: str) -> OwnStyle | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM video_styles WHERE id = ?", (style_id,)).fetchone()
    return _from_row(row) if row else None


def list_all() -> list[OwnStyle]:
    """In the order in which they were made."""
    with connection() as conn:
        rows = conn.execute("SELECT * FROM video_styles ORDER BY created_at, rowid")
        return [_from_row(row) for row in rows]


def update(style_id: str, **changes: Any) -> None:
    assert changes and set(changes) <= {"name", "look", "written_by"}
    with connection() as conn:
        conn.execute(
            f"UPDATE video_styles SET {', '.join(f'{name} = ?' for name in changes)} "  # noqa: S608
            "WHERE id = ?",
            [*changes.values(), style_id],
        )


def delete(style_id: str) -> None:
    """Also from the log and the backups, like everything the user typed."""
    with connection() as conn:
        conn.execute("DELETE FROM video_styles WHERE id = ?", (style_id,))
    empty_log()
    schema.remove_style_from_backups(style_id)
