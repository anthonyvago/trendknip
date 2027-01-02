"""The rights choice per source, and the state of its file."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from typing import Literal

from . import connection, store
from .models import Source, utcnow

#: "made": by TrendKnip itself. The user never chooses that one.
Basis = Literal["own", "permission", "creative_commons", "made"]
Contribution = Literal["voice", "intro", "own_material"]


@dataclass
class Rights:
    basis: Basis
    note: str = ""
    attribution: str = ""
    confirmed_at: str = field(default_factory=utcnow)
    #: What the user adds to a video of someone else. None: the user did not say.
    contribution: list[Contribution] | None = None


def get(source_id: str) -> Rights | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM source_rights WHERE source_id = ?", (source_id,)
        ).fetchone()
    return _from_row(row) if row else None


def get_all() -> dict[str, Rights]:
    """Per source, in one query for the list of projects."""
    with connection() as conn:
        rows = conn.execute("SELECT * FROM source_rights").fetchall()
    return {row["source_id"]: _from_row(row) for row in rows}


def _from_row(row: sqlite3.Row) -> Rights:
    return Rights(
        row["basis"],
        row["note"] or "",
        row["attribution"] or "",
        row["confirmed_at"],
        json.loads(row["contribution"]) if row["contribution"] else None,
    )


def save(source_id: str, rights: Rights) -> None:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO source_rights
                (source_id, basis, note, attribution, confirmed_at, contribution)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
                basis = excluded.basis,
                note = excluded.note,
                attribution = excluded.attribution,
                confirmed_at = excluded.confirmed_at,
                contribution = excluded.contribution
            """,
            (
                source_id,
                rights.basis,
                rights.note,
                rights.attribution,
                rights.confirmed_at,
                None if rights.contribution is None else json.dumps(rights.contribution),
            ),
        )


def find_by_url(url: str) -> Source | None:
    """The project of this address, which for a YouTube video is always the same one."""
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM sources WHERE url = ? ORDER BY created_at DESC LIMIT 1", (url,)
        ).fetchone()
    return Source.from_row(row) if row else None


def find_or_create(new: Source) -> Source:
    """The source of this address, or ``new`` when there is none yet."""
    assert new.url
    with connection() as conn:
        # Takes the write lock first, so two quick clicks do not make two projects.
        conn.execute("BEGIN IMMEDIATE")
        return find_by_url(new.url) or store.create_source(new)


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

    Choosing or downloading the file, an analysis, and an export all count as use. Not videos
    that were made from a text: for those there is no original elsewhere.
    """
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT sources.* FROM sources
            JOIN jobs ON jobs.source_id = sources.id
            LEFT JOIN clips ON clips.job_id = jobs.id
            LEFT JOIN exports ON exports.clip_id = clips.id
            WHERE file_state = 'present'
                AND file_changed_at < :moment
                AND sources.id NOT IN (SELECT source_id FROM generations WHERE source_id NOTNULL)
            GROUP BY sources.id
            HAVING MAX(exports.created_at) < :moment
                AND MAX(COALESCE(jobs.finished_at, jobs.created_at)) < :moment
                AND SUM(jobs.status IN ('queued', 'running')) = 0
            """,
            {"moment": moment},
        ).fetchall()
    return [Source.from_row(row) for row in rows]


def delete_never_started(before: str) -> None:
    """Forget videos from the feed that were chosen before this moment and never analysed."""
    with connection() as conn:
        rows = conn.execute(
            f"""
            SELECT id FROM sources WHERE {store.NEVER_STARTED} AND NOT EXISTS (
                SELECT 1 FROM source_rights
                WHERE source_id = sources.id AND confirmed_at >= ?
            )
            """,  # noqa: S608 - fixed text
            (before,),
        ).fetchall()
    for row in rows:
        store.delete_source(row["id"])  # also from the log and the backups


def follow_feed() -> None:
    """Keep details of a project only as long as the feed or a pasted link has them.

    Both are refreshed or deleted within 30 days. After that a project keeps the title,
    the link, the rights, and the attribution (SPECIFICATION.md, 6.3).
    """
    known = """
        SELECT s.id, COALESCE(v.channel_title, l.channel) AS channel,
               COALESCE(v.duration_s, l.duration_s, 0) AS duration_s
        FROM sources AS s
        LEFT JOIN feed_videos AS v ON v.video_id = s.video_id
        LEFT JOIN links AS l ON l.url = s.url
        WHERE s.url IS NOT NULL
    """
    with connection() as conn:
        # Only rows that differ, because this runs often.
        conn.execute(
            f"UPDATE sources SET channel = known.channel FROM ({known}) AS known"  # noqa: S608
            " WHERE sources.id = known.id AND sources.channel IS NOT known.channel"
        )
        # Once there is a file, the duration comes from that file.
        conn.execute(
            f"UPDATE sources SET duration_s = known.duration_s FROM ({known}) AS known"  # noqa: S608
            " WHERE sources.id = known.id AND file_state = 'pending'"
            " AND sources.duration_s != known.duration_s"
        )
