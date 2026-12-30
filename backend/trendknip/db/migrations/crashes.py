"""Phase 2: recognise a job that takes the whole app down with it."""

SQL = """
-- how often the app stopped without warning while this job was running
ALTER TABLE jobs ADD COLUMN crashes INTEGER NOT NULL DEFAULT 0;
"""
