"""Nothing in the app costs money any more, so nothing waits for a yes to costs.

``cost_json``, ``allowed_json``, and the table ``made_voices`` of earlier versions stay, and
nothing reads them.
"""

SQL = """
UPDATE creation_videos SET status = 'cancelled'
    WHERE status IN ('waiting', 'working')
      AND creation_id IN (SELECT id FROM creations WHERE status = 'asks');
UPDATE creations SET status = 'cancelled' WHERE status = 'asks';
UPDATE jobs SET provider = 'quick'
    WHERE provider IN ('anthropic', 'openai', 'gemini') AND status <> 'done';
UPDATE creations SET cost_json = NULL, allowed_json = '{}';
"""
