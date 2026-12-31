"""Figures of published clips, typed in by the user. They never leave this computer."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass

from . import connection
from .models import utcnow


@dataclass(frozen=True)
class Figures:
    """As YouTube Studio shows them. None: not filled in."""

    views: int | None = None
    engaged_views: int | None = None
    viewed_percent: float | None = None
    average_percent: float | None = None


@dataclass(frozen=True)
class Traits:
    """What could make a difference, and can be chosen in the app."""

    #: None with an introduction: the clip then opens with the user, whom nobody judged.
    opens_with_question: bool | None
    #: Without filler, silence, or anything else the app warns about.
    opens_well: bool | None
    duration_s: float
    without_pauses: bool
    text_on_screen: bool
    #: None for a clip the user marked: nobody judged it.
    score: int | None
    #: An introduction or a comment of the user. None for figures from before that existed.
    own_voice: bool | None = None


@dataclass(frozen=True)
class Result:
    clip_id: str
    channel_id: str
    figures: Figures
    traits: Traits


def save(clip_id: str, channel_id: str, figures: Figures, traits: Traits) -> None:
    """Store the figures. The traits stay as they were the first time."""
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO clip_results (clip_id, channel_id, views, engaged_views,
                                      viewed_percent, average_percent, traits_json, updated_at)
            VALUES (:clip_id, :channel_id, :views, :engaged_views,
                    :viewed_percent, :average_percent, :traits, :now)
            ON CONFLICT (clip_id, channel_id) DO UPDATE SET
                views = excluded.views, engaged_views = excluded.engaged_views,
                viewed_percent = excluded.viewed_percent,
                average_percent = excluded.average_percent, updated_at = excluded.updated_at
            """,
            {
                "clip_id": clip_id,
                "channel_id": channel_id,
                "traits": json.dumps(asdict(traits)),
                "now": utcnow(),
                **asdict(figures),
            },
        )


def delete(clip_id: str, channel_id: str) -> None:
    with connection() as conn:
        conn.execute(
            "DELETE FROM clip_results WHERE clip_id = ? AND channel_id = ?", (clip_id, channel_id)
        )


def list_all() -> list[Result]:
    with connection() as conn:
        rows = conn.execute("SELECT * FROM clip_results").fetchall()
    return [_from_row(row) for row in rows]


def _from_row(row: sqlite3.Row) -> Result:
    figures = Figures(
        row["views"], row["engaged_views"], row["viewed_percent"], row["average_percent"]
    )
    return Result(
        row["clip_id"], row["channel_id"], figures, Traits(**json.loads(row["traits_json"]))
    )
