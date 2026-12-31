"""The logo and the title of a clip."""

SQL = """
ALTER TABLE clip_edits ADD COLUMN logo INTEGER;  -- NULL follows the settings
ALTER TABLE clip_edits ADD COLUMN title_card_json TEXT NOT NULL
    DEFAULT '{"show": "never", "text": null}';
"""
