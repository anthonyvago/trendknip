"""Rules for a theme (SPECIFICATION.md, 10.3)."""

from __future__ import annotations

from .files import JsonFolder
from .validation import choice, color, identifier, name, number, record

SUFFIX = ".trendknip-theme"

#: Defined in frontend/src/themes/themes.ts.
BUILTIN_IDS = frozenset({"montage", "daylight", "high-contrast"})

COLORS = ("bg", "surface", "text", "muted", "accent", "onAccent", "good", "bad")

THEME = record(
    {
        "id": identifier,
        "name": name,
        "mode": choice("dark", "light"),
        "colors": record(dict.fromkeys(COLORS, color)),
        "shape": record({"radius": number(0, 24)}),
        "type": record({"scale": number(0.8, 1.4)}),
        "density": choice("comfortable", "compact"),
    }
)

themes = JsonFolder("themes", THEME, SUFFIX)
