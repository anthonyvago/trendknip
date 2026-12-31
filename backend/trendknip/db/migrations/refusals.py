"""Websites that refused a video, and until when the app leaves them alone (7.2)."""

SQL = """
CREATE TABLE website_rests (
    website TEXT PRIMARY KEY,
    until   REAL NOT NULL,   -- seconds since 1970
    pause_s REAL NOT NULL    -- how long this rest is; the next one is twice as long
);
"""
