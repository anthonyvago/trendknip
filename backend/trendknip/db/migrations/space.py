"""How much room an analysis needed when the disk was full."""

SQL = """
ALTER TABLE jobs ADD COLUMN needed_bytes INTEGER;
ALTER TABLE jobs ADD COLUMN free_bytes INTEGER;
"""
