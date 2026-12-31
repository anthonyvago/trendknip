"""Phase 2: error codes, file state, and per-clip framing."""

SQL = """
ALTER TABLE sources ADD COLUMN video_id TEXT;
ALTER TABLE sources ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0;
-- 'pending' until a file is downloaded or chosen, 'removed' after clean-up
ALTER TABLE sources ADD COLUMN file_state TEXT NOT NULL DEFAULT 'present';
ALTER TABLE sources ADD COLUMN subtitles_path TEXT;

ALTER TABLE jobs ADD COLUMN error_code TEXT;

ALTER TABLE clips ADD COLUMN provider TEXT NOT NULL DEFAULT '';

ALTER TABLE clip_edits ADD COLUMN caption_position REAL;
ALTER TABLE clip_edits ADD COLUMN framing_json TEXT NOT NULL
    DEFAULT '{"mode": "auto", "x": 0.5, "y": 0.5}';
"""
