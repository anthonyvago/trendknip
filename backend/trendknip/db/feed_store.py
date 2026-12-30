"""Stand-in for the store of the feed (phase 3). Dropped when branches are merged."""

from __future__ import annotations

from dataclasses import dataclass

from . import connection


@dataclass
class FeedVideo:
    video_id: str
    title: str
    channel_id: str
    channel_title: str
    thumbnail_url: str
    published_at: str
    duration_s: int
    view_count: int | None
    license: str
    live_state: str
    language: str | None
    first_seen_at: str
    refreshed_at: str


def get_video(video_id: str) -> FeedVideo | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM feed_videos WHERE video_id = ?", (video_id,)).fetchone()
    return FeedVideo(**row) if row else None
