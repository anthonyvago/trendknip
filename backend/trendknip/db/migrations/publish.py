"""Phase 5: posts sent to Postiz."""

SQL = """
-- No foreign keys: a publication is the user's record of what was posted, and it
-- outlives the clean-up of clips and exports.
CREATE TABLE publications (
    id                TEXT PRIMARY KEY,
    -- Publications of one request. They share an uploaded file.
    batch_id          TEXT NOT NULL,
    clip_id           TEXT NOT NULL,
    clip_title        TEXT NOT NULL,
    export_id         TEXT NOT NULL,
    integration_id    TEXT NOT NULL,
    channel_name      TEXT NOT NULL,
    provider          TEXT NOT NULL,
    mode              TEXT NOT NULL CHECK (mode IN ('draft','schedule','now')),
    content           TEXT NOT NULL,
    title             TEXT NOT NULL,
    settings_json     TEXT NOT NULL,
    own_contribution  TEXT NOT NULL,
    scheduled_at      TEXT,
    status            TEXT NOT NULL
                      CHECK (status IN ('pending','uploaded','draft','scheduled',
                                        'published','failed')),
    media_id          TEXT,
    media_path        TEXT,
    -- Written before the post is created and cleared when it certainly was not.
    -- Set without a remote_post_id means: the outcome is unknown.
    create_started_at TEXT,
    remote_post_id    TEXT,
    remote_url        TEXT,
    error_code        TEXT,
    error             TEXT,
    retry_at          TEXT,
    failed_at         TEXT,
    created_at        TEXT NOT NULL
);
CREATE INDEX idx_publications_batch ON publications(batch_id);
CREATE INDEX idx_publications_moment ON publications(COALESCE(scheduled_at, created_at));
"""
