"""A project opens as soon as its clips exist, and the framing follows (5.6)."""

SQL = """
-- 0: the app still looks for the faces in the clips, in the background.
ALTER TABLE jobs ADD COLUMN framed INTEGER NOT NULL DEFAULT 1;
"""
