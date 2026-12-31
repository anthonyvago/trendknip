"""Phase 4: the rights choice per video."""

SQL = """
CREATE TABLE source_rights (
    source_id    TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
    basis        TEXT NOT NULL CHECK (basis IN ('own', 'permission', 'creative_commons')),
    note         TEXT,
    attribution  TEXT,
    confirmed_at TEXT NOT NULL
);

-- When the file was chosen, downloaded, or removed
ALTER TABLE sources ADD COLUMN file_changed_at TEXT NOT NULL DEFAULT '';
UPDATE sources SET file_changed_at = created_at;

-- 1 once the user agreed to import this unusually large video
ALTER TABLE sources ADD COLUMN large_confirmed INTEGER NOT NULL DEFAULT 0;
"""
