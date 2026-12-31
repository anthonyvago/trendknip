"""What the user adds to a video of someone else (SPECIFICATION.md, 3.2)."""

SQL = """
-- A JSON list of choices. NULL: the user did not say.
ALTER TABLE source_rights ADD COLUMN contribution TEXT;
"""
