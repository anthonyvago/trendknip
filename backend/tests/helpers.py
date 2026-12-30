"""Shared test helpers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from trendknip import config
from trendknip.app import create_app
from trendknip.db import connection
from trendknip.db.models import utcnow
from trendknip.security import TOKEN_HEADER, Security

TOKEN = "test-token-0123456789"


def make_client(*, authenticated: bool = True) -> TestClient:
    """A client that talks to the app the way the desktop shell does."""
    return TestClient(
        create_app(Security(TOKEN)),
        base_url="http://127.0.0.1:8000",
        headers={TOKEN_HEADER: TOKEN} if authenticated else {},
    )


def enable_youtube_import() -> None:
    settings = config.load()
    settings.imports.youtube_enabled = True
    settings.imports.youtube_consent_at = utcnow()
    config.save(settings)


def add_feed_video(
    video_id: str,
    *,
    title: str = "A talk",
    channel_title: str = "Maker",
    duration_s: int = 2,
    license: str = "youtube",
) -> None:
    """Put a video in the feed, as the synchronisation would."""
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO feed_videos (video_id, title, channel_id, channel_title, thumbnail_url,
                                     published_at, duration_s, license, live_state,
                                     first_seen_at, refreshed_at)
            VALUES (?, ?, 'UC1', ?, '', '2026-01-01', ?, ?, 'none', ?, ?)
            """,
            (video_id, title, channel_title, duration_s, license, utcnow(), utcnow()),
        )
