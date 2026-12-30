"""Phase 2: remember where the analysis cut a clip, so that a trim can be undone."""

SQL = """
-- The user can trim a clip and change their mind. Empty for clips from before this.
ALTER TABLE clips ADD COLUMN found_start_s REAL;
ALTER TABLE clips ADD COLUMN found_end_s REAL;
ALTER TABLE clips ADD COLUMN found_start_word INTEGER;
ALTER TABLE clips ADD COLUMN found_end_word INTEGER;
UPDATE clips SET found_start_s = start_s, found_end_s = end_s,
    found_start_word = start_word, found_end_word = end_word WHERE user_trimmed = 0;
"""
