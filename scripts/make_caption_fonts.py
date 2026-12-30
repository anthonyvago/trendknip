"""Cut the static caption fonts out of the variable fonts of the interface.

libass cannot be relied on to pick a weight from a variable font, so the captions use one
file per weight. Run this only when a font in ``frontend/src/fonts`` is replaced:

    cd backend && uv run python ../scripts/make_caption_fonts.py
"""

from __future__ import annotations

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "frontend" / "src" / "fonts"
TARGET = ROOT / "backend" / "trendknip" / "assets" / "fonts"

#: The other axes stay at one position. The preview in the interface has to use the same.
FAMILIES = {"Inter": {"opsz": 14}, "Archivo": {"wdth": 100}}
WEIGHTS = {"Regular": 400, "Bold": 700}

#: Names of the variable font that would hide the plain family name.
VARIABLE_NAME_IDS = (16, 17, 21, 22, 25)
WINDOWS_ENGLISH = (3, 1, 0x409)


def main() -> None:
    for family, axes in FAMILIES.items():
        for style, weight in WEIGHTS.items():
            variable = TTFont(SOURCE / f"{family}-Variable.ttf")
            font = instantiateVariableFont(variable, {"wght": weight, **axes})
            names = font["name"]
            for name_id in VARIABLE_NAME_IDS:
                names.removeNames(nameID=name_id)
            for name_id, text in {
                1: family,
                2: style,
                3: f"TrendKnip;{family}-{style}",
                4: f"{family} {style}",
                6: f"{family}-{style}",
            }.items():
                names.setName(text, name_id, *WINDOWS_ENGLISH)
            bold = style == "Bold"
            font["OS/2"].usWeightClass = weight
            # Bits 0 (italic), 5 (bold), and 6 (regular) say the same thing again.
            font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0x61) | (0x20 if bold else 0x40)
            font["head"].macStyle = int(bold)
            if "STAT" in font:
                del font["STAT"]
            font.save(TARGET / f"{family}-{style}.ttf")


if __name__ == "__main__":
    main()
