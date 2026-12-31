"""Texts for viewers per clip, and where its point is made. Older clips have none."""

SQL = """
ALTER TABLE clips ADD COLUMN titles_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE clips ADD COLUMN opening_text TEXT NOT NULL DEFAULT '';
ALTER TABLE clips ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE clips ADD COLUMN hashtags_json TEXT NOT NULL DEFAULT '[]';
-- The last word of the sentence that is the point.
ALTER TABLE clips ADD COLUMN payoff_word INTEGER;
"""
