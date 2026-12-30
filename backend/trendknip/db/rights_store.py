"""The rights choice per source, and the state of its file."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from . import connection, store
from .models import Source, utcnow

Basis = Literal["own", "permission", "creative_commons"]


@dataclass
class Rights:
    basis: Basis
    note: str = ""
    attribution: str = ""
    confirmed_at: str = field(default_factory=utcnow)


def get(source_id: str) -> Rights | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM source_rights WHERE source_id = ?", (source_id,)
        ).fetchone()
    if row is None:
        return None
    return Rights(row["basis"], row["note"] or "", row["attribution"] or "", row["confirmed_at"])


def save(source_id: str, rights: Rights) -> None:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO source_rights (source_id, basis, note, attribution, confirmed_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
                basis = excluded.basis,
                note = excluded.note,
                attribution = excluded.attribution,
                confirmed_at = excluded.confirmed_at
            """,
            (source_id, rights.basis, rights.note, rights.attribution, rights.confirmed_at),
        )


def find_by_video(video_id: str) -> Source | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM sources WHERE video_id = ? ORDER BY created_at DESC LIMIT 1",
            (video_id,),
        ).fetchone()
    return Source.from_row(row) if row else None


def find_or_create(new: Source) -> Source:
    """The source of this video, or ``new`` when there is none yet."""
    assert new.video_id
    with connection() as conn:
        # Takes the write lock first, so two quick clicks do not make two projects.
        conn.execute("BEGIN IMMEDIATE")
        return find_by_video(new.video_id) or store.create_source(new)


def save_file(source: Source) -> None:
    """Store what is known about the new or removed file of an existing source."""
    with connection() as conn:
        conn.execute(
            """
            UPDATE sources SET path = ?, filename = ?, file_state = ?, size_bytes = ?,
                duration_s = ?, width = ?, height = ?, fps = ?, has_audio = ?, has_video = ?,
                file_changed_at = ?
            WHERE id = ?
            """,
            (
                source.path,
                source.filename,
                source.file_state,
                source.size_bytes,
                source.duration_s,
                source.width,
                source.height,
                source.fps,
                int(source.has_audio),
                int(source.has_video),
                utcnow(),
                source.id,
            ),
        )


def confirm_large(source_id: str) -> None:
    with connection() as conn:
        conn.execute("UPDATE sources SET large_confirmed = 1 WHERE id = ?", (source_id,))


def is_large_confirmed(source_id: str) -> bool:
    with connection() as conn:
        row = conn.execute(
            "SELECT large_confirmed FROM sources WHERE id = ?", (source_id,)
        ).fetchone()
    return bool(row and row[0])


def has_active_job(source_id: str) -> bool:
    with connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM jobs WHERE source_id = ? AND status IN ('queued', 'running') LIMIT 1",
            (source_id,),
        ).fetchone()
    return row is not None


def has_clips(source_id: str) -> bool:
    with connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM clips JOIN jobs ON jobs.id = clips.job_id WHERE source_id = ? LIMIT 1",
            (source_id,),
        ).fetchone()
    return row is not None


def list_unused_since(moment: str) -> list[Source]:
    """Exported sources whose file nobody needed since ``moment``.

    Choosing or downloading the file, an analysis, and an export all count as use.
    """
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT sources.* FROM sources
            JOIN jobs ON jobs.source_id = sources.id
            LEFT JOIN clips ON clips.job_id = jobs.id
            LEFT JOIN exports ON exports.clip_id = clips.id
            WHERE file_state = 'present'
                AND COALESCE(file_changed_at, sources.created_at) < :moment
            GROUP BY sources.id
            HAVING MAX(exports.created_at) < :moment
                AND MAX(COALESCE(jobs.finished_at, jobs.created_at)) < :moment
                AND SUM(jobs.status IN ('queued', 'running')) = 0
            """,
            {"moment": moment},
        ).fetchall()
    return [Source.from_row(row) for row in rows]


def list_job_ids(source_id: str) -> list[str]:
    with connection() as conn:
        rows = conn.execute("SELECT id FROM jobs WHERE source_id = ?", (source_id,)).fetchall()
    return [row["id"] for row in rows]


def follow_feed() -> None:
    """Keep YouTube details of a project only as long as the feed has them.

    The feed refreshes or deletes its records within 30 days. After that a project
    keeps the title, the link, the rights, and the attribution (SPECIFICATION.md, 6.3).
    """
    with connection() as conn:
        conn.execute(
            """
            UPDATE sources SET channel = (
                SELECT channel_title FROM feed_videos WHERE feed_videos.video_id = sources.video_id
            ) WHERE video_id IS NOT NULL
            """
        )
        # Once there is a file, the duration comes from that file.
        conn.execute(
            """
            UPDATE sources SET duration_s = COALESCE((
                SELECT duration_s FROM feed_videos WHERE feed_videos.video_id = sources.video_id
            ), 0) WHERE video_id IS NOT NULL AND file_state = 'pending'
            """
        )
