"""Natural voices on the computer (SPECIFICATION.md, 8.8)."""

#: A video without a chosen voice had the first one of the computer. From now on that means the
#: one that the app recommends, so the videos that are there say what they have.
SQL = """
UPDATE creations SET options_json = json_set(options_json, '$.voice.id', 'system:')
    WHERE json_valid(options_json)
    AND json_extract(options_json, '$.voice.kind') = 'computer'
    AND coalesce(json_extract(options_json, '$.voice.id'), '') = '';
"""
