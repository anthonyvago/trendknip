"""Voices that a service made from a description of the user."""

from __future__ import annotations

from dataclasses import astuple, dataclass, field

from . import connection
from .models import new_id, utcnow


@dataclass(frozen=True)
class MadeVoice:
    voice_id: str
    name: str
    description: str
    language: str
    id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=utcnow)


#: In the order of the fields of MadeVoice.
_COLUMNS = "voice_id, name, description, language, id, created_at"


def add(voice: MadeVoice) -> MadeVoice:
    with connection() as conn:
        conn.execute(
            f"INSERT INTO made_voices ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",  # noqa: S608
            astuple(voice),
        )
    return voice


def list_all() -> list[MadeVoice]:
    """The newest first."""
    with connection() as conn:
        rows = conn.execute(
            f"SELECT {_COLUMNS} FROM made_voices ORDER BY created_at DESC, rowid DESC"  # noqa: S608
        ).fetchall()
    return [MadeVoice(*row) for row in rows]


def get(made_id: str) -> MadeVoice | None:
    return next((voice for voice in list_all() if voice.id == made_id), None)


def rename(made_id: str, name: str) -> None:
    with connection() as conn:
        conn.execute("UPDATE made_voices SET name = ? WHERE id = ?", (name, made_id))


def delete(made_id: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM made_voices WHERE id = ?", (made_id,))
