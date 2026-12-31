"""The user's own footage behind videos from a prompt (SPECIFICATION.md, 8.8)."""

SQL = """
CREATE TABLE footage (
    id         TEXT PRIMARY KEY,
    -- Where the user keeps it. The app does not copy it, except when a browser sent it.
    path       TEXT NOT NULL UNIQUE,
    filename   TEXT NOT NULL,
    owned      INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    width      INTEGER NOT NULL,
    height     INTEGER NOT NULL,
    added_at   TEXT NOT NULL
);

-- Parts that were in a video, so the next video gets another one.
CREATE TABLE footage_parts (
    footage_id TEXT NOT NULL REFERENCES footage(id) ON DELETE CASCADE,
    start_s    REAL NOT NULL,
    end_s      REAL NOT NULL,
    PRIMARY KEY (footage_id, start_s, end_s)
);
"""
