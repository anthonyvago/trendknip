"""Themes and caption styles made by the user (SPECIFICATION.md, 8.2 and 10.3).

Both are small JSON files in the data directory, so they are easy to share. The
built-in ones live elsewhere: themes in the interface, caption styles in
``pipeline/captions.py``.
"""

from .styles import styles
from .themes import themes

__all__ = ["styles", "themes"]
