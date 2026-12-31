"""Phase 4, later: links the user pasted (SPECIFICATION.md, 7.2)."""

SQL = """
-- What a pasted link led to, until it becomes a project or is forgotten.
CREATE TABLE links (
    id              TEXT PRIMARY KEY,
    url             TEXT NOT NULL UNIQUE,
    -- YouTube ID, or NULL for another website
    video_id        TEXT,
    -- NULL: the feed knows this video, and its record counts
    title           TEXT,
    channel         TEXT,
    duration_s      REAL,
    estimated_bytes INTEGER,
    -- Such as 'CC BY', and only a licence that allows clips
    license         TEXT,
    checked_at      TEXT NOT NULL
);
CREATE INDEX idx_sources_url ON sources(url);
"""

#: What a website told us does not belong in a file that stays for months.
REMOVE_DETAILS = (
    "DELETE FROM links",
    "UPDATE sources SET channel = NULL WHERE url IS NOT NULL AND channel IS NOT NULL",
)
