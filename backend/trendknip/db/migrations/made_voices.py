"""Voices that a service made from a description of the user (SPECIFICATION.md, 8.8)."""

SQL = """
CREATE TABLE made_voices (
    id          TEXT PRIMARY KEY,
    voice_id    TEXT NOT NULL UNIQUE,  -- as everywhere: the service, and its own id
    name        TEXT NOT NULL,
    description TEXT NOT NULL,         -- in the words of the user
    language    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""
