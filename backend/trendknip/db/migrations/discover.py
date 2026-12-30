"""Stand-in for the tables of phase 3. Dropped when branches are merged."""

SQL = """
CREATE TABLE feed_videos (
    video_id TEXT PRIMARY KEY, title TEXT NOT NULL, channel_id TEXT, channel_title TEXT,
    thumbnail_url TEXT, published_at TEXT, duration_s INTEGER, view_count INTEGER,
    license TEXT, live_state TEXT, language TEXT,
    first_seen_at TEXT NOT NULL, refreshed_at TEXT NOT NULL
);
"""
