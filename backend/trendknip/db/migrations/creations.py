"""Videos from a prompt (SPECIFICATION.md, 8.8)."""

SQL = """
CREATE TABLE creations (
    id            TEXT PRIMARY KEY,
    prompt        TEXT NOT NULL,
    plan_json     TEXT NOT NULL,
    options_json  TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('working', 'asks', 'done', 'cancelled')),
    cost_json     TEXT,
    allowed_json  TEXT NOT NULL DEFAULT '{}',
    job_id        TEXT REFERENCES jobs(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE creation_videos (
    id          TEXT PRIMARY KEY,
    creation_id TEXT NOT NULL REFERENCES creations(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    status      TEXT NOT NULL CHECK (
        status IN ('waiting', 'working', 'needs_voice', 'done', 'failed', 'cancelled')
    ),
    step        TEXT NOT NULL DEFAULT '',
    step_done   INTEGER NOT NULL DEFAULT 0,
    step_of     INTEGER NOT NULL DEFAULT 0,
    error_code  TEXT,
    outdated    INTEGER NOT NULL DEFAULT 0,
    story_json  TEXT,
    wish        TEXT NOT NULL DEFAULT '',
    clip_id     TEXT REFERENCES clips(id) ON DELETE SET NULL
);
CREATE INDEX idx_creation_videos ON creation_videos(creation_id, position);

-- The same table with one more basis. SQLite cannot change a CHECK.
CREATE TABLE new_source_rights (
    source_id    TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
    basis        TEXT NOT NULL
        CHECK (basis IN ('own', 'permission', 'creative_commons', 'made')),
    note         TEXT,
    attribution  TEXT,
    confirmed_at TEXT NOT NULL,
    contribution TEXT
);
INSERT INTO new_source_rights (source_id, basis, note, attribution, confirmed_at, contribution)
    SELECT source_id, basis, note, attribution, confirmed_at, contribution FROM source_rights;
DROP TABLE source_rights;
ALTER TABLE new_source_rights RENAME TO source_rights;
"""
