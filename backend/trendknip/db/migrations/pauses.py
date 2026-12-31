"""Pauses that are cut out of a clip. Existing clips keep theirs."""

SQL = """
ALTER TABLE clip_edits ADD COLUMN pauses TEXT NOT NULL DEFAULT 'keep';
-- The pauses that stay after all, by the index of the word after each.
ALTER TABLE clip_edits ADD COLUMN kept_pauses_json TEXT NOT NULL DEFAULT '[]';
"""
