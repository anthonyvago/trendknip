"""The user's own voice in a clip."""

SQL = """
ALTER TABLE clip_edits ADD COLUMN voice_json TEXT NOT NULL
    DEFAULT '{"parts": [], "script": null}';
"""
