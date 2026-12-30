"""Rules for a caption style (SPECIFICATION.md, 8.2). Fields: ``CaptionStyle`` in docs/API.md."""

from __future__ import annotations

from .files import JsonFolder
from .validation import choice, color, flag, identifier, name, nullable, number, record

SUFFIX = ".trendknip-style"

#: Fields the API adds. They say something about this computer, not about the style.
READ_ONLY = frozenset({"builtin", "css_font_scale"})

STYLE = record(
    {
        "id": identifier,
        "name": name,
        "font": choice("Anton", "Inter", "Archivo"),
        "size": number(0.02, 0.12),
        "primary": color,
        "accent": nullable(color),
        "outline": color,
        "outline_width": number(0, 12),
        "shadow": number(0, 10),
        "bold": flag,
        "all_caps": flag,
        "position": number(0, 0.9),
        "words_per_line": number(1, 10, whole=True),
        "animation": choice("none", "scale", "karaoke"),
        "scale_percent": number(100, 160, whole=True),
        "box": nullable(record({"color": color, "opacity": number(0, 1)})),
    }
)

styles = JsonFolder("styles", STYLE, SUFFIX)
