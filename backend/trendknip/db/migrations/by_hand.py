"""Texts that the user changed for posting without Postiz."""

SQL = """
-- Only what the user changed. Without a row, the app suggests a text.
CREATE TABLE post_texts (
    clip_id  TEXT NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    title    TEXT NOT NULL,
    content  TEXT NOT NULL,
    PRIMARY KEY (clip_id, platform)
);
"""
