"""Looks and characters the user saved, and examples."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..create.inspiration.finding import Finding
from ..create.look import Character, Look
from . import connection
from .models import new_id, utcnow

Kind = Literal["link", "video", "picture", "text"]


class Inspiration(BaseModel):
    id: str = Field(default_factory=new_id)
    kind: Kind
    name: str
    url: str | None = None
    status: Literal["reading", "ready", "failed"] = "reading"
    error_code: str | None = None
    #: Only a part could be used, see docs/API.md.
    limited: bool = False
    seen_by_ai: bool = False
    finding: Finding | None = None
    created_at: str = Field(default_factory=utcnow)


# --------------------------------------------------------------------------
# My looks and my characters
# --------------------------------------------------------------------------


def list_looks() -> list[Look]:
    with connection() as conn:
        rows = conn.execute("SELECT look_json FROM looks ORDER BY created_at, rowid").fetchall()
    return [Look.model_validate_json(row[0]) for row in rows]


def save_look(look: Look) -> Look:
    _save("looks", "look_json", look.id, look.model_dump_json())
    return look


def list_characters() -> list[Character]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT character_json FROM characters ORDER BY created_at, rowid"
        ).fetchall()
    return [Character.model_validate_json(row[0]) for row in rows]


def save_character(character: Character) -> Character:
    _save("characters", "character_json", character.id, character.model_dump_json())
    return character


def _save(table: Literal["looks", "characters"], column: str, item_id: str, content: str) -> None:
    with connection() as conn:
        conn.execute(
            f"INSERT INTO {table} (id, {column}, created_at) VALUES (?, ?, ?)"  # noqa: S608
            f" ON CONFLICT(id) DO UPDATE SET {column} = excluded.{column}",
            (item_id, content, utcnow()),
        )


def exists(table: Literal["looks", "characters"], item_id: str) -> bool:
    with connection() as conn:
        found = conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (item_id,))  # noqa: S608
        return found.fetchone() is not None


def count(table: Literal["looks", "characters"]) -> int:
    with connection() as conn:
        found: int = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
    return found


def delete(table: Literal["looks", "characters", "inspirations"], item_id: str) -> None:
    with connection() as conn:
        conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))  # noqa: S608


# --------------------------------------------------------------------------
# Examples
# --------------------------------------------------------------------------


def add_inspiration(item: Inspiration) -> Inspiration:
    with connection() as conn:
        conn.execute(
            "INSERT INTO inspirations (id, kind, name, url, status, limited, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                *(item.id, item.kind, item.name, item.url, item.status),
                *(item.limited, item.created_at),
            ),
        )
    return item


def finish_inspiration(item: Inspiration) -> None:
    """Write down how reading ended. Nothing happens when the user took it away meanwhile."""
    with connection() as conn:
        conn.execute(
            "UPDATE inspirations SET name = ?, status = ?, error_code = ?, limited = ?,"
            " seen_by_ai = ?, finding_json = ? WHERE id = ?",
            (
                item.name,
                item.status,
                item.error_code,
                item.limited,
                item.seen_by_ai,
                item.finding.model_dump_json() if item.finding else None,
                item.id,
            ),
        )


def get_inspiration(item_id: str) -> Inspiration | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM inspirations WHERE id = ?", (item_id,)).fetchone()
    return _inspiration(row) if row else None


def _inspiration(row: sqlite3.Row) -> Inspiration:
    values: dict[str, Any] = dict(row)
    found = values.pop("finding_json")
    values["finding"] = Finding.model_validate_json(found) if found else None
    return Inspiration.model_validate(values)


def interrupted_inspirations() -> None:
    """After a crash nobody reads them any more."""
    with connection() as conn:
        conn.execute(
            "UPDATE inspirations SET status = 'failed', error_code = 'internal'"
            " WHERE status = 'reading'"
        )


def unused_inspirations(older_than: timedelta) -> list[str]:
    """What no creation uses any more, apart from what the user may still be busy with."""
    limit = (datetime.now(UTC) - older_than).isoformat(timespec="seconds")
    with connection() as conn:
        rows = conn.execute(
            "SELECT id FROM inspirations WHERE created_at < ? AND id NOT IN ("
            " SELECT used.value FROM creations,"
            " json_each(creations.options_json, '$.inspirations') AS used)",
            (limit,),
        ).fetchall()
    return [row[0] for row in rows]


def list_inspiration_ids() -> set[str]:
    with connection() as conn:
        return {row[0] for row in conn.execute("SELECT id FROM inspirations")}
