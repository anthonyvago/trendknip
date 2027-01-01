"""CRUD operations over the TrendKnip database.

Every function opens its own transaction via :func:`trendknip.db.connection`,
so callers don't manage commits. Functions are synchronous; async callers should
wrap them in ``asyncio.to_thread``.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass
from typing import Any

from . import connection, empty_log, schema
from .models import (
    Clip,
    ClipEdit,
    ClipStatus,
    Export,
    Job,
    JobStatus,
    Source,
    Transcript,
    Voice,
    utcnow,
)

# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------


_SOURCE_COLUMNS = (
    *("type", "url", "filename", "path", "title", "channel", "duration_s", "width", "height"),
    *("fps", "has_audio", "has_video", "created_at", "video_id", "size_bytes", "file_state"),
    *("subtitles_path", "file_changed_at"),
)


def create_source(source: Source) -> Source:
    columns = ("id", *_SOURCE_COLUMNS)
    with connection() as conn:
        conn.execute(
            f"INSERT INTO sources ({', '.join(columns)}) "  # noqa: S608 - fixed column names
            f"VALUES ({', '.join('?' * len(columns))})",
            [getattr(source, column) for column in columns],
        )
    return source


def list_source_ids() -> set[str]:
    with connection() as conn:
        return {row["id"] for row in conn.execute("SELECT id FROM sources")}


#: What belongs to the media file of a source.
FILE_COLUMNS = (
    *("filename", "path", "duration_s", "width", "height", "fps", "has_audio", "has_video"),
    *("size_bytes", "file_state", "file_changed_at"),
)


def update_source(source: Source, columns: tuple[str, ...] = _SOURCE_COLUMNS) -> Source:
    """Save the named fields of an existing source.

    Work that takes long names only what it found out. The user can have changed
    something else in the meantime.
    """
    assert set(columns) <= set(_SOURCE_COLUMNS)
    assignments = ", ".join(f"{column} = ?" for column in columns)
    with connection() as conn:
        conn.execute(
            f"UPDATE sources SET {assignments} WHERE id = ?",  # noqa: S608 - fixed column names
            [*(getattr(source, column) for column in columns), source.id],
        )
    return source


def delete_source(source_id: str) -> None:
    """Remove a source with its jobs, transcripts, clips, and export records.

    Also from the backups, and in such a way that nothing stays readable in the files.
    """
    with connection() as conn:
        conn.execute(
            "DELETE FROM links WHERE url = (SELECT url FROM sources WHERE id = ?)", (source_id,)
        )
        conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    empty_log()
    schema.remove_source_from_backups(source_id)


def get_source(source_id: str) -> Source | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    return Source.from_row(row) if row else None


#: A video from the feed whose analysis was never started: no file and no job.
NEVER_STARTED = (
    "sources.type = 'youtube' AND sources.file_state = 'pending'"
    " AND NOT EXISTS (SELECT 1 FROM jobs WHERE jobs.source_id = sources.id)"
)


def find_same_file(filename: str, size_bytes: int) -> Source | None:
    """A project with this file: the same name and exactly the same size."""
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM sources WHERE filename = ? AND size_bytes = ?"
            " AND file_state = 'present' ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (filename, size_bytes),
        ).fetchone()
    return Source.from_row(row) if row else None


def list_sources() -> list[Source]:
    """All projects of the user, newest first, without videos whose analysis was never started."""
    with connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM sources WHERE NOT ({NEVER_STARTED})"  # noqa: S608 - fixed text
            " ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    return [Source.from_row(r) for r in rows]


# --------------------------------------------------------------------------
# Jobs
# --------------------------------------------------------------------------


def create_job(job: Job) -> Job:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO jobs (id, source_id, status, current_stage, progress, error,
                              error_code, provider, settings_json, created_at, updated_at,
                              started_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job.id,
                job.source_id,
                job.status,
                job.current_stage,
                job.progress,
                job.error,
                job.error_code,
                job.provider,
                json.dumps(job.settings),
                job.created_at,
                job.updated_at,
                job.started_at,
                job.finished_at,
            ),
        )
    return job


def get_job(job_id: str) -> Job | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return Job.from_row(row) if row else None


def list_jobs(status: JobStatus | None = None) -> list[Job]:
    """Every job, newest first."""
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM jobs WHERE :status IS NULL OR status = :status
            ORDER BY created_at DESC, rowid DESC
            """,
            {"status": status},
        ).fetchall()
    return [Job.from_row(r) for r in rows]


def list_unframed() -> list[Job]:
    """Finished jobs whose clips still wait for their framing, newest first."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE status = 'done' AND framed = 0"
            " ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    return [Job.from_row(row) for row in rows]


def list_job_ids() -> set[str]:
    with connection() as conn:
        return {row["id"] for row in conn.execute("SELECT id FROM jobs")}


def list_jobs_for_source(source_id: str) -> list[Job]:
    with connection() as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE source_id = ?", (source_id,)).fetchall()
    return [Job.from_row(r) for r in rows]


class _Unset:
    """Sentinel distinguishing "leave this alone" from "set this to NULL".

    Without it, nullable columns can only ever be written, never cleared — a
    retried job would keep displaying the error message from its failed run.
    """

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return "UNSET"


UNSET = _Unset()


def update_job(
    job_id: str,
    *,
    status: JobStatus | None = None,
    current_stage: str | None = None,
    progress: float | None = None,
    provider: str | None = None,
    settings: dict[str, Any] | None = None,
    crashes: int | None = None,
    put_first: int | None = None,
    framed: bool | None = None,
    error: str | None | _Unset = UNSET,
    error_code: str | None | _Unset = UNSET,
    needed_bytes: int | None | _Unset = UNSET,
    free_bytes: int | None | _Unset = UNSET,
    started_at: str | None | _Unset = UNSET,
    finished_at: str | None | _Unset = UNSET,
) -> None:
    """Patch the supplied fields. Omitted fields are left untouched.

    Nullable fields take :data:`UNSET` as their default, so passing ``None``
    explicitly clears them.

    ``updated_at`` is always refreshed so the UI can detect staleness.
    """
    fields: dict[str, Any] = {"updated_at": utcnow()}
    for name, value in (
        ("status", status),
        ("current_stage", current_stage),
        ("progress", progress),
        ("provider", provider),
        ("settings_json", None if settings is None else json.dumps(settings)),
        ("crashes", crashes),
        ("put_first", put_first),
        ("framed", framed),
    ):
        if value is not None:
            fields[name] = value

    nullable: tuple[tuple[str, str | int | None | _Unset], ...] = (
        ("error", error),
        ("error_code", error_code),
        ("needed_bytes", needed_bytes),
        ("free_bytes", free_bytes),
        ("started_at", started_at),
        ("finished_at", finished_at),
    )
    for name, patch in nullable:
        if not isinstance(patch, _Unset):
            fields[name] = patch

    assignments = ", ".join(f"{name} = ?" for name in fields)
    with connection() as conn:
        conn.execute(
            f"UPDATE jobs SET {assignments} WHERE id = ?",  # noqa: S608 - fixed column names
            (*fields.values(), job_id),
        )


# --------------------------------------------------------------------------
# Transcripts
# --------------------------------------------------------------------------


def upsert_transcript(transcript: Transcript) -> Transcript:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO transcripts (job_id, json_path, language, model,
                                     has_diarization, word_count, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                json_path = excluded.json_path,
                language = excluded.language,
                model = excluded.model,
                has_diarization = excluded.has_diarization,
                word_count = excluded.word_count,
                source = excluded.source
            """,
            (
                transcript.job_id,
                transcript.json_path,
                transcript.language,
                transcript.model,
                int(transcript.has_diarization),
                transcript.word_count,
                transcript.source,
                transcript.created_at,
            ),
        )
    return transcript


def get_transcript(job_id: str) -> Transcript | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM transcripts WHERE job_id = ?", (job_id,)).fetchone()
    return Transcript.from_row(row) if row else None


# --------------------------------------------------------------------------
# Clips
# --------------------------------------------------------------------------


def replace_clips(job_id: str, clips: list[Clip]) -> list[Clip]:
    """Swap in a fresh set of clips for a job.

    Used when highlight detection reruns — a retry should not leave the previous
    run's candidates behind.
    """
    with connection() as conn:
        conn.execute("DELETE FROM clips WHERE job_id = ?", (job_id,))
        _insert_clips(conn, clips)
    return clips


def put_clip(clip: Clip) -> Clip:
    """Add a clip with everything it has, or give one that is there another part of the video.

    What the user chose for it stays, except what points at words of the earlier part.
    """
    with connection() as conn:
        if conn.execute("SELECT 1 FROM clips WHERE id = ?", (clip.id,)).fetchone() is None:
            _insert_clips(conn, [clip])
            return clip
        conn.execute(
            """
            UPDATE clips SET start_s = :start_s, end_s = :end_s, start_word = :start_word,
                end_word = :end_word, found_start_s = :start_s, found_end_s = :end_s,
                found_start_word = :start_word, found_end_word = :end_word,
                payoff_word = :payoff_word, user_trimmed = 0
            WHERE id = :id
            """,
            vars(clip),
        )
        conn.execute(
            """
            UPDATE clip_edits SET edited_words_json = '{}', kept_pauses_json = '[]',
                kept_fillers_json = '[]'
            WHERE clip_id = ?
            """,
            (clip.id,),
        )
    return clip


def trim_made_clip(clip_id: str, first: int, last: int, start_s: float, end_s: float) -> None:
    """Keep the trim of the user after another voice read the same words."""
    with connection() as conn:
        conn.execute(
            "UPDATE clips SET start_word = ?, end_word = ?, start_s = ?, end_s = ?,"
            " user_trimmed = 1 WHERE id = ?",
            (first, last, start_s, end_s, clip_id),
        )


def describe_clip(clip_id: str, *, title: str, description: str, hashtags: list[str]) -> None:
    """The texts for viewers, of a clip that the app wrote itself."""
    with connection() as conn:
        conn.execute(
            "UPDATE clips SET title = ?, titles_json = ?, description = ?, hashtags_json = ?"
            " WHERE id = ?",
            (
                title,
                json.dumps([title], ensure_ascii=False),
                description,
                json.dumps(hashtags, ensure_ascii=False),
                clip_id,
            ),
        )


def _insert_clips(conn: sqlite3.Connection, clips: list[Clip]) -> None:
    conn.executemany(
        """
        INSERT INTO clips (id, job_id, rank, start_s, end_s, start_word, end_word,
                           title, hook, score, reason, status, user_trimmed, created_at,
                           provider, found_start_s, found_end_s, found_start_word,
                           found_end_word, titles_json, opening_text, description,
                           hashtags_json, payoff_word, clear_captions)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                c.id,
                c.job_id,
                c.rank,
                c.start_s,
                c.end_s,
                c.start_word,
                c.end_word,
                c.title,
                c.hook,
                c.score,
                c.reason,
                c.status,
                int(c.user_trimmed),
                c.created_at,
                c.provider,
                c.start_s,
                c.end_s,
                c.start_word,
                c.end_word,
                json.dumps(c.titles, ensure_ascii=False),
                c.opening_text,
                c.description,
                json.dumps(c.hashtags, ensure_ascii=False),
                c.payoff_word,
                c.clear_captions,
            )
            for c in clips
        ],
    )


def add_clip(clip: Clip) -> Clip:
    """Add one clip after the others of its job. The rest of its fields keep their defaults."""
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO clips (id, job_id, start_s, end_s, start_word, end_word, title,
                               provider, created_at, found_start_s, found_end_s,
                               found_start_word, found_end_word, clear_captions, rank)
            SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                   COALESCE(MAX(rank), 0) + 1 FROM clips WHERE job_id = ?
            """,
            (
                *(clip.id, clip.job_id, clip.start_s, clip.end_s, clip.start_word),
                *(clip.end_word, clip.title, clip.provider, clip.created_at),
                *(clip.found_start_s, clip.found_end_s),
                *(clip.found_start_word, clip.found_end_word, clip.clear_captions, clip.job_id),
            ),
        )
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip.id,)).fetchone()
    return Clip.from_row(row)


def get_clip(clip_id: str) -> Clip | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    return Clip.from_row(row) if row else None


def list_clips(job_id: str) -> list[Clip]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM clips WHERE job_id = ? ORDER BY rank ASC", (job_id,)
        ).fetchall()
    return [Clip.from_row(r) for r in rows]


@dataclass
class ClipCounts:
    total: int = 0
    #: Approved or exported, so ready to publish.
    approved: int = 0


def count_clips(job_id: str | None = None) -> dict[str, ClipCounts]:
    """Per job that has clips. All jobs in one query, for the list of projects."""
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT job_id, COUNT(*) AS total, SUM(status IN ('kept', 'exported')) AS approved
            FROM clips WHERE :job_id IS NULL OR job_id = :job_id GROUP BY job_id
            """,
            {"job_id": job_id},
        ).fetchall()
    return {row["job_id"]: ClipCounts(row["total"], row["approved"]) for row in rows}


def update_clip(
    clip_id: str,
    *,
    start_s: float | None = None,
    end_s: float | None = None,
    start_word: int | None = None,
    end_word: int | None = None,
    title: str | None = None,
    status: ClipStatus | None = None,
    user_trimmed: bool | None = None,
    clear_captions: bool | None = None,
) -> None:
    fields: dict[str, Any] = {}
    for name, value in (
        ("start_s", start_s),
        ("end_s", end_s),
        ("start_word", start_word),
        ("end_word", end_word),
        ("title", title),
        ("status", status),
        ("clear_captions", clear_captions),
    ):
        if value is not None:
            fields[name] = value
    if user_trimmed is not None:
        fields["user_trimmed"] = int(user_trimmed)

    if not fields:
        return

    assignments = ", ".join(f"{name} = ?" for name in fields)
    with connection() as conn:
        conn.execute(
            f"UPDATE clips SET {assignments} WHERE id = ?",  # noqa: S608 - fixed column names
            (*fields.values(), clip_id),
        )


# --------------------------------------------------------------------------
# Clip edits
# --------------------------------------------------------------------------


def upsert_clip_edit(edit: ClipEdit) -> ClipEdit:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO clip_edits (clip_id, edited_words_json, caption_style, ratio,
                                    caption_position, framing_json, pauses, kept_pauses_json,
                                    updated_at, logo, title_card_json, voice_json,
                                    cut_fillers, kept_fillers_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(clip_id) DO UPDATE SET
                edited_words_json = excluded.edited_words_json,
                caption_style = excluded.caption_style,
                ratio = excluded.ratio,
                caption_position = excluded.caption_position,
                framing_json = excluded.framing_json,
                pauses = excluded.pauses,
                kept_pauses_json = excluded.kept_pauses_json,
                updated_at = excluded.updated_at,
                logo = excluded.logo,
                title_card_json = excluded.title_card_json,
                voice_json = excluded.voice_json,
                cut_fillers = excluded.cut_fillers,
                kept_fillers_json = excluded.kept_fillers_json
            """,
            (
                edit.clip_id,
                json.dumps(edit.word_edits),
                edit.caption_style,
                edit.ratio,
                edit.caption_position,
                json.dumps(asdict(edit.framing)),
                edit.pauses,
                json.dumps(edit.kept_pauses),
                utcnow(),
                edit.logo,
                json.dumps(asdict(edit.title_card)),
                json.dumps(asdict(edit.voice)),
                edit.cut_fillers,
                json.dumps(edit.kept_fillers),
            ),
        )
    return edit


def list_voice_recordings() -> set[str]:
    """The recordings that a clip uses."""
    with connection() as conn:
        rows = conn.execute("SELECT voice_json FROM clip_edits").fetchall()
    return {part.recording for row in rows for part in Voice.from_json(row[0]).parts}


def get_clip_edit(clip_id: str) -> ClipEdit | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM clip_edits WHERE clip_id = ?", (clip_id,)).fetchone()
    return ClipEdit.from_row(row) if row else None


# --------------------------------------------------------------------------
# Exports
# --------------------------------------------------------------------------


def create_export(export: Export) -> Export:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO exports (id, clip_id, path, ratio, style, size_bytes, created_at,
                                 fingerprint, traits_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                export.id,
                export.clip_id,
                export.path,
                export.ratio,
                export.style,
                export.size_bytes,
                export.created_at,
                export.fingerprint,
                json.dumps(asdict(export.traits) if export.traits else {}),
            ),
        )
    return export


def get_export(export_id: str) -> Export | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM exports WHERE id = ?", (export_id,)).fetchone()
    return Export.from_row(row) if row else None


def list_exports(clip_id: str) -> list[Export]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM exports WHERE clip_id = ? ORDER BY created_at DESC, rowid DESC",
            (clip_id,),
        ).fetchall()
    return [Export.from_row(r) for r in rows]


def list_all_exports() -> list[Export]:
    with connection() as conn:
        rows = conn.execute("SELECT * FROM exports").fetchall()
    return [Export.from_row(r) for r in rows]
