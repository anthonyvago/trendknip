"""Captions that keep out of the way of the buttons, and filler words that are cut out.

Clips from before this keep the place of their captions.
"""

SQL = """
ALTER TABLE clips ADD COLUMN clear_captions INTEGER NOT NULL DEFAULT 0;
ALTER TABLE clip_edits ADD COLUMN cut_fillers INTEGER NOT NULL DEFAULT 0;
-- The filler words that stay after all, by the index of the first word of each.
ALTER TABLE clip_edits ADD COLUMN kept_fillers_json TEXT NOT NULL DEFAULT '[]';
"""
