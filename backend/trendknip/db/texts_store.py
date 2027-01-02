"""Texts for a platform that the user changed, to post a clip without Postiz."""

from __future__ import annotations

from . import connection


def get(clip_id: str, platform: str) -> tuple[str, str] | None:
    """Title and text, or None when the user changed nothing."""
    with connection() as conn:
        row = conn.execute(
            "SELECT title, content FROM post_texts WHERE clip_id = ? AND platform = ?",
            (clip_id, platform),
        ).fetchone()
    return (row["title"], row["content"]) if row else None


def save(clip_id: str, platform: str, title: str, content: str) -> None:
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO post_texts (clip_id, platform, title, content) VALUES (?, ?, ?, ?)
            ON CONFLICT (clip_id, platform) DO UPDATE SET
                title = excluded.title, content = excluded.content
            """,
            (clip_id, platform, title, content),
        )


def forget(clip_id: str, platform: str) -> None:
    with connection() as conn:
        conn.execute(
            "DELETE FROM post_texts WHERE clip_id = ? AND platform = ?", (clip_id, platform)
        )
