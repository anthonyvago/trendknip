"""Publications: what was sent to Postiz, and how far each one got."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field, fields
from typing import Any, Literal

from . import connection
from .models import utcnow

Mode = Literal["draft", "schedule", "now"]
Status = Literal["pending", "uploaded", "draft", "scheduled", "published", "failed"]


@dataclass
class Publication:
    id: str
    batch_id: str
    clip_id: str
    clip_title: str
    export_id: str
    integration_id: str
    channel_name: str
    provider: str
    mode: Mode
    content: str
    title: str = ""
    settings: dict[str, Any] = field(default_factory=dict)
    own_contribution: str = ""
    scheduled_at: str | None = None
    status: Status = "pending"
    media_id: str | None = None
    media_path: str | None = None
    create_started_at: str | None = None
    remote_post_id: str | None = None
    remote_url: str | None = None
    error_code: str | None = None
    error: str | None = None
    retry_at: str | None = None
    failed_at: str | None = None
    created_at: str = field(default_factory=utcnow)

    @property
    def sending(self) -> bool:
        return self.status in ("pending", "uploaded")

    @property
    def outcome_unknown(self) -> bool:
        return self.create_started_at is not None and self.remote_post_id is None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Publication:
        values = dict(row)
        values["settings"] = json.loads(values.pop("settings_json"))
        return cls(**values)


_COLUMNS = {f.name for f in fields(Publication)} - {"settings"}


def create(publications: list[Publication]) -> None:
    """Store all publications of a request, or none."""
    with connection() as conn:
        _insert(conn, publications)


def replace(publication_id: str, new: Publication) -> None:
    """Put a changed publication in the place of an earlier one."""
    with connection() as conn:
        _insert(conn, [new])
        conn.execute("DELETE FROM publications WHERE id = ?", (publication_id,))


def _insert(conn: sqlite3.Connection, publications: list[Publication]) -> None:
    columns = sorted(_COLUMNS)
    names = ", ".join([*columns, "settings_json"])
    marks = ", ".join("?" * (len(columns) + 1))
    conn.executemany(
        f"INSERT INTO publications ({names}) VALUES ({marks})",  # noqa: S608 - fixed names
        [
            (*(getattr(item, name) for name in columns), json.dumps(item.settings))
            for item in publications
        ],
    )


def get(publication_id: str) -> Publication | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM publications WHERE id = ?", (publication_id,)).fetchone()
    return Publication.from_row(row) if row else None


def list_for_clip(clip_id: str, integration_id: str) -> list[Publication]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM publications WHERE clip_id = ? AND integration_id = ?",
            (clip_id, integration_id),
        ).fetchall()
    return [Publication.from_row(row) for row in rows]


def list_for_source(source_id: str) -> list[Publication]:
    """Publications of clips of a source, in order of their moment."""
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT publications.* FROM publications
            JOIN clips ON clips.id = publications.clip_id
            JOIN jobs ON jobs.id = clips.job_id
            WHERE jobs.source_id = ?
            ORDER BY COALESCE(scheduled_at, publications.created_at), publications.id
            """,
            (source_id,),
        ).fetchall()
    return [Publication.from_row(row) for row in rows]


def list_all() -> list[Publication]:
    return list_between(None, None)


def list_between(start: str | None, end: str | None) -> list[Publication]:
    """Publications with their moment in ``[start, end)``, in order of that moment."""
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM publications
            WHERE (:start IS NULL OR COALESCE(scheduled_at, created_at) >= :start)
              AND (:end IS NULL OR COALESCE(scheduled_at, created_at) < :end)
            ORDER BY COALESCE(scheduled_at, created_at), created_at, id
            """,
            {"start": start, "end": end},
        ).fetchall()
    return [Publication.from_row(row) for row in rows]


def update(publication_id: str, **values: Any) -> None:
    unknown = set(values) - _COLUMNS
    if unknown:
        raise ValueError(f"Unknown columns: {sorted(unknown)}")
    assignments = ", ".join(f"{name} = ?" for name in values)
    with connection() as conn:
        conn.execute(
            f"UPDATE publications SET {assignments} WHERE id = ?",  # noqa: S608 - checked above
            (*values.values(), publication_id),
        )


def mark_create_started(publication_id: str) -> None:
    """Record that the post is about to be created, durably.

    The database normally runs with ``synchronous = NORMAL``, where a power cut can
    undo the last commits. Losing this one could mean posting twice.
    """
    with connection() as conn:
        conn.execute("PRAGMA synchronous = FULL")
    try:
        update(publication_id, create_started_at=utcnow())
    finally:
        with connection() as conn:
            conn.execute("PRAGMA synchronous = NORMAL")


def shared_media(batch_id: str, clip_id: str) -> tuple[str, str] | None:
    """The upload of this clip by another publication of the same request."""
    with connection() as conn:
        row = conn.execute(
            """
            SELECT media_id, media_path FROM publications
            WHERE batch_id = ? AND clip_id = ? AND media_id IS NOT NULL LIMIT 1
            """,
            (batch_id, clip_id),
        ).fetchone()
    return (row["media_id"], row["media_path"]) if row else None


def fail_interrupted(publication_id: str | None = None) -> None:
    """Stop what was being sent when the app closed, or one that got stuck.

    Not resumed by itself: "post now" from days ago must not suddenly go out.
    """
    with connection() as conn:
        conn.execute(
            """
            UPDATE publications
            SET status = 'failed', error = NULL,
                failed_at = COALESCE(create_started_at, created_at),
                error_code = CASE WHEN create_started_at IS NOT NULL AND remote_post_id IS NULL
                                  THEN 'unknown_outcome' ELSE 'interrupted' END
            WHERE status IN ('pending', 'uploaded') AND (:id IS NULL OR id = :id)
            """,
            {"id": publication_id},
        )


def delete(publication_id: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM publications WHERE id = ?", (publication_id,))
