"""What a clip was like in an export, to compare the figures of what people saw."""

SQL = """
-- '{}' for exports from before this: not known.
ALTER TABLE exports ADD COLUMN traits_json TEXT NOT NULL DEFAULT '{}';
-- These described the clip when the figures were filled in, not the one that was published.
UPDATE clip_results SET traits_json = '{}';
"""
