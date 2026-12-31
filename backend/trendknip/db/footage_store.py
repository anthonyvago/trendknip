"""Footage of the user for videos from a prompt, and the parts that were used."""

from __future__ import annotations

from dataclasses import astuple, dataclass, field

from . import connection
from .models import new_id, utcnow


@dataclass(frozen=True)
class Footage:
    path: str
    filename: str
    owned: bool
    size_bytes: int
    duration_s: float
    width: int
    height: int
    id: str = field(default_factory=new_id)
    added_at: str = field(default_factory=utcnow)


#: In the order of the fields of Footage.
_COLUMNS = "path, filename, owned, size_bytes, duration_s, width, height, id, added_at"


def add(footage: Footage) -> Footage:
    """Store it. A file that is there already keeps its id, with its newest details."""
    with connection() as conn:
        conn.execute(
            f"""
            INSERT INTO footage ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                size_bytes = excluded.size_bytes, duration_s = excluded.duration_s,
                width = excluded.width, height = excluded.height
            """,  # noqa: S608 - fixed column names
            astuple(footage),
        )
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM footage WHERE path = ?",  # noqa: S608
            (footage.path,),
        ).fetchone()
    return _footage(tuple(row))


def _footage(row: tuple[object, ...]) -> Footage:
    path, filename, owned, *rest = row
    return Footage(path, filename, bool(owned), *rest)  # type: ignore[arg-type,call-arg]


def list_all() -> list[Footage]:
    with connection() as conn:
        rows = conn.execute(
            f"SELECT {_COLUMNS} FROM footage ORDER BY added_at, rowid"  # noqa: S608
        ).fetchall()
    return [_footage(tuple(row)) for row in rows]


def get(footage_id: str) -> Footage | None:
    return next((footage for footage in list_all() if footage.id == footage_id), None)


def remove(footage_id: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM footage WHERE id = ?", (footage_id,))


def add_part(footage_id: str, start_s: float, end_s: float) -> None:
    with connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO footage_parts VALUES (?, ?, ?)", (footage_id, start_s, end_s)
        )


def list_parts() -> dict[str, list[tuple[float, float]]]:
    parts: dict[str, list[tuple[float, float]]] = {}
    with connection() as conn:
        for footage_id, start_s, end_s in conn.execute("SELECT * FROM footage_parts"):
            parts.setdefault(footage_id, []).append((start_s, end_s))
    return parts
