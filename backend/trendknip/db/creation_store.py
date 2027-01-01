"""Videos from a prompt."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from typing import Any

from ..create.model import AnyVoice, Cost, Creation, Options, Plan, Story, Video
from . import connection

_VIDEO_FIELDS = {
    *(
        "status",
        "step",
        "step_done",
        "step_of",
        "error_code",
        "outdated",
        "clip_id",
        "position",
        "wish",
    ),
}


_JSON = {"story_json": "story", "voice_json": "voice", "voice_before_json": "voice_before"}


def add(creation: Creation) -> Creation:
    with connection() as conn:
        conn.execute(
            "INSERT INTO creations (id, prompt, plan_json, options_json, status, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                creation.id,
                creation.prompt,
                creation.plan.model_dump_json(),
                creation.options.model_dump_json(),
                creation.status,
                creation.created_at,
            ),
        )
        for video in creation.videos:
            _add_video(conn, video)
    return creation


def add_video(video: Video) -> Video:
    with connection() as conn:
        _add_video(conn, video)
    return video


def _add_video(conn: sqlite3.Connection, video: Video) -> None:
    conn.execute(
        "INSERT INTO creation_videos (id, creation_id, position, status, story_json)"
        " VALUES (?, ?, ?, ?, ?)",
        (video.id, video.creation_id, video.position, video.status, _story(video.story)),
    )


def _story(story: Story | None) -> str | None:
    return story.model_dump_json() if story else None


def get(creation_id: str) -> Creation | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM creations WHERE id = ?", (creation_id,)).fetchone()
        return _creation(conn, row) if row else None


def list_all(limit: int = -1) -> list[Creation]:
    """The newest first."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM creations ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
        )
        return [_creation(conn, row) for row in rows.fetchall()]


def list_ids() -> set[str]:
    with connection() as conn:
        return {row[0] for row in conn.execute("SELECT id FROM creations")}


def _creation(conn: sqlite3.Connection, row: sqlite3.Row) -> Creation:
    videos = conn.execute(
        "SELECT * FROM creation_videos WHERE creation_id = ? ORDER BY position", (row["id"],)
    )
    return Creation(
        id=row["id"],
        prompt=row["prompt"],
        plan=Plan.model_validate_json(row["plan_json"]),
        options=Options.model_validate_json(row["options_json"]),
        status=row["status"],
        cost=Cost.model_validate_json(row["cost_json"]) if row["cost_json"] else None,
        allowed=json.loads(row["allowed_json"]),
        job_id=row["job_id"],
        created_at=row["created_at"],
        videos=[_video(video) for video in videos],
    )


def _video(row: sqlite3.Row) -> Video:
    values: dict[str, Any] = {"outdated": bool(row["outdated"])}
    for key in row.keys():  # noqa: SIM118 - a row is not a dict
        if name := _JSON.get(key):
            values[name] = json.loads(row[key]) if row[key] else None
        elif key != "outdated":
            values[key] = row[key]
    return Video.model_validate(values)


def find_clip(clip_id: str) -> Video | None:
    """The video that a clip is."""
    with connection() as conn:
        row = conn.execute("SELECT * FROM creation_videos WHERE clip_id = ?", (clip_id,)).fetchone()
    return _video(row) if row else None


def of_job(job_id: str) -> Creation | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM creations WHERE job_id = ?", (job_id,)).fetchone()
        return _creation(conn, row) if row else None


def set_voices(video_id: str, voice: AnyVoice | None, before: AnyVoice | None) -> None:
    with connection() as conn:
        conn.execute(
            "UPDATE creation_videos SET voice_json = ?, voice_before_json = ? WHERE id = ?",
            (
                voice.model_dump_json() if voice else None,
                before.model_dump_json() if before else None,
                video_id,
            ),
        )


def get_video(video_id: str) -> Video | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM creation_videos WHERE id = ?", (video_id,)).fetchone()
    return _video(row) if row else None


def update(creation_id: str, **fields: Any) -> None:
    """Change ``status``, ``cost``, ``allowed``, ``job_id``, or ``options``."""
    values: dict[str, Callable[[Any], Any]] = {
        "status": lambda value: value,
        "job_id": lambda value: value,
        "allowed": json.dumps,
        "cost": lambda value: value.model_dump_json() if value else None,
        "options": lambda value: value.model_dump_json(),
    }
    columns = {"cost": "cost_json", "options": "options_json", "allowed": "allowed_json"}
    names = [columns.get(name, name) for name in fields]
    with connection() as conn:
        conn.execute(
            f"UPDATE creations SET {', '.join(f'{n} = ?' for n in names)} WHERE id = ?",  # noqa: S608
            (*(values[name](value) for name, value in fields.items()), creation_id),
        )


def forget_story(video_id: str, wish: str = "") -> None:
    """So another one is written."""
    with connection() as conn:
        conn.execute(
            "UPDATE creation_videos SET story_json = NULL, wish = ? WHERE id = ?", (wish, video_id)
        )


def update_video(video_id: str, *, story: Story | None = None, **fields: Any) -> None:
    """Change what is given. See :func:`forget_story` for taking a story away."""
    if unknown := fields.keys() - _VIDEO_FIELDS:
        raise ValueError(f"Unknown fields: {', '.join(sorted(unknown))}")
    if story is not None:
        fields["story_json"] = _story(story)
    if not fields:
        return
    names = ", ".join(f"{name} = ?" for name in fields)
    with connection() as conn:
        conn.execute(
            f"UPDATE creation_videos SET {names} WHERE id = ?",  # noqa: S608 - names checked
            (*fields.values(), video_id),
        )


def delete(creation_id: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM creations WHERE id = ?", (creation_id,))
