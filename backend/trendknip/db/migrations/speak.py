"""Another voice for one video, and the one before it (SPECIFICATION.md, 8.8)."""

SQL = """
ALTER TABLE creation_videos ADD COLUMN voice_json TEXT;         -- NULL: that of the creation
ALTER TABLE creation_videos ADD COLUMN voice_before_json TEXT;
"""
