"""Phase 2: remember what an export looked like, to notice later changes to the clip."""

SQL = """
ALTER TABLE exports ADD COLUMN fingerprint TEXT NOT NULL DEFAULT '';
"""
