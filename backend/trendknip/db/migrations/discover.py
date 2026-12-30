"""Phase 3: the feed (SPECIFICATION.md, 12.1)."""

SQL = """
CREATE TABLE feed_sources (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL CHECK (kind IN ('popular','topic','channel')),
    label           TEXT NOT NULL,
    params_json     TEXT NOT NULL,
    enabled         INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL,
    last_attempt_at TEXT,
    last_synced_at  TEXT,
    last_error      TEXT
);

CREATE TABLE feed_videos (
    video_id      TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    channel_id    TEXT NOT NULL,
    channel_title TEXT NOT NULL,
    category_id   TEXT,
    thumbnail_url TEXT NOT NULL,
    published_at  TEXT NOT NULL,
    duration_s    INTEGER NOT NULL,
    view_count    INTEGER,
    license       TEXT NOT NULL,
    live_state    TEXT NOT NULL,
    language      TEXT,
    first_seen_at TEXT NOT NULL,
    refreshed_at  TEXT NOT NULL
);
CREATE INDEX idx_feed_videos_refreshed ON feed_videos(refreshed_at);

-- The answer of YouTube per sync. Earlier answers stay for a while, so a list
-- that is being read does not change.
CREATE TABLE feed_items (
    feed_source_id TEXT NOT NULL REFERENCES feed_sources(id) ON DELETE CASCADE,
    synced_at      TEXT NOT NULL,
    video_id       TEXT NOT NULL REFERENCES feed_videos(video_id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,
    PRIMARY KEY (feed_source_id, synced_at, video_id)
);
CREATE INDEX idx_feed_items_video ON feed_items(video_id);

CREATE TABLE feed_marks (
    video_id   TEXT PRIMARY KEY,
    state      TEXT NOT NULL CHECK (state IN ('seen','saved','hidden')),
    updated_at TEXT NOT NULL
);

CREATE TABLE feed_hidden_channels (
    channel_id    TEXT PRIMARY KEY,
    channel_title TEXT,
    refreshed_at  TEXT NOT NULL,
    hidden_at     TEXT NOT NULL
);

CREATE TABLE quota_usage (
    day_pacific TEXT NOT NULL,
    bucket      TEXT NOT NULL CHECK (bucket IN ('search','general')),
    used        INTEGER NOT NULL DEFAULT 0,
    manual      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day_pacific, bucket)
);

-- The feed works at first use. Without a region it follows the settings.
INSERT INTO feed_sources (id, kind, label, params_json, created_at)
VALUES ('popular', 'popular', '', '{}', strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'));
"""

#: Takes out what YouTube told us. The rules of YouTube allow keeping that for 30
#: days, and a backup stays much longer. What the user chose stays. Without the
#: times of the last sync, the feed fills itself again after restoring.
REMOVE_API_DATA = (
    "DELETE FROM feed_items",
    "DELETE FROM feed_videos",
    "UPDATE feed_hidden_channels SET channel_title = NULL",
    "UPDATE feed_sources SET label = json_extract(params_json, '$.channel_id')"
    " WHERE kind = 'channel'",
    "UPDATE feed_sources SET last_attempt_at = NULL, last_synced_at = NULL, last_error = NULL",
)
