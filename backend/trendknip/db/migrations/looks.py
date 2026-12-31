"""Looks, characters, and the examples that a look was made from (SPECIFICATION.md, 8.9)."""

SQL = """
CREATE TABLE looks (
    id         TEXT PRIMARY KEY,
    look_json  TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE characters (
    id             TEXT PRIMARY KEY,
    character_json TEXT NOT NULL,
    created_at     TEXT NOT NULL
);
CREATE TABLE inspirations (
    id           TEXT PRIMARY KEY,
    kind         TEXT NOT NULL CHECK (kind IN ('link', 'video', 'picture', 'text')),
    name         TEXT NOT NULL,
    url          TEXT,
    status       TEXT NOT NULL CHECK (status IN ('reading', 'ready', 'failed')),
    error_code   TEXT,
    limited      INTEGER NOT NULL DEFAULT 0,
    seen_by_ai   INTEGER NOT NULL DEFAULT 0,
    finding_json TEXT,                -- only words, colours, and numbers
    created_at   TEXT NOT NULL
);
"""
