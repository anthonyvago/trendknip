"""The order the user chose in the queue, which outlives the app."""

SQL = """
-- 0: in the order they were started. The highest number was put first last, and goes first.
ALTER TABLE jobs ADD COLUMN put_first INTEGER NOT NULL DEFAULT 0;
"""
