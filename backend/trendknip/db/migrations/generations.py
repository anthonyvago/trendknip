"""Videos made from a text with ComfyUI, and styles for them (SPECIFICATION.md, 7.6)."""

SQL = """
CREATE TABLE video_styles (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    idea       TEXT NOT NULL,
    -- Empty as long as the AI still has to answer.
    look       TEXT NOT NULL,
    written_by TEXT NOT NULL CHECK (written_by IN ('ai','user','failed')),
    created_at TEXT NOT NULL
);

CREATE TABLE generations (
    -- Also the id of the source that is made of it.
    id          TEXT PRIMARY KEY,
    -- "pictures" are the examples of a style.
    kind        TEXT NOT NULL CHECK (kind IN ('video','pictures')),
    -- Of a fixed style or one of the user, and its text at that moment.
    style_id    TEXT NOT NULL,
    look        TEXT NOT NULL,
    prompt      TEXT NOT NULL,
    ratio       TEXT NOT NULL,
    seconds     INTEGER NOT NULL,
    quality     TEXT NOT NULL,
    seed        INTEGER NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('queued','running','done','failed','cancelled')),
    -- Where the job was sent, and its ID there. Stored before sending.
    server      TEXT,
    remote_id   TEXT,
    error_code  TEXT,
    -- Only once it is done.
    source_id   TEXT REFERENCES sources(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL,
    started_at  TEXT,
    finished_at TEXT
);
"""

REMOVE_ONE = ["DELETE FROM generations WHERE id = ?"]
REMOVE_STYLE = ["DELETE FROM video_styles WHERE id = ?"]
