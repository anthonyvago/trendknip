"""What the user read about a published clip in YouTube Studio."""

SQL = """
CREATE TABLE clip_results (
    clip_id         TEXT NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
    -- The channel in Postiz, or empty for a clip the user uploaded without Postiz.
    channel_id      TEXT NOT NULL,
    views           INTEGER,
    engaged_views   INTEGER,
    viewed_percent  REAL,
    average_percent REAL,
    -- The clip as it was when the figures were first filled in. It can change later.
    traits_json     TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    PRIMARY KEY (clip_id, channel_id)
);
"""
