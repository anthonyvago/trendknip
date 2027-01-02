"""Text over and instead of pictures: the name in an ad, and a title card.

Drawn with skia in a thread of the server, like the portraits: a single picture takes some
milliseconds.
"""

from __future__ import annotations

import colorsys
from pathlib import Path

from ..look import Look

WIDTH, HEIGHT = 1080, 1920
_FONTS = Path(__file__).parents[2] / "assets" / "fonts"
#: Background, second background, and accent. Calm enough to stand next to real pictures.
_COLOURS = (
    ("16324f", "0b1a2b", "ffb703"),
    ("2d1e2f", "17101a", "f7a072"),
    ("12372a", "08201a", "fbfada"),
    ("3a2618", "1e130c", "ffd6a5"),
    ("1f2041", "10112a", "ff8fa3"),
)


def colours_for(seed: int, look: Look | None) -> tuple[int, int, int]:
    """The same three in a whole video, as 0xAARRGGBB."""
    first, second, accent = _COLOURS[seed % len(_COLOURS)]
    if look:
        accent = look.palette.accents[0].removeprefix("#")
        first, second = _dark(look.palette.sky), _dark(look.palette.ground, 0.13)
    a, b, c = (0xFF000000 | int(value, 16) for value in (first, second, accent))
    return a, b, c


def _dark(colour: str, light: float = 0.22) -> str:
    """White letters have to be readable on it."""
    text = colour.removeprefix("#")
    r, g, b = (int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))
    h, lightness, s = colorsys.rgb_to_hls(r, g, b)
    return "".join(
        f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(h, min(light, lightness), s)
    )


def name_plate(lines: list[str], accent: int, target: Path) -> Path:
    """A name with at most one line below it, on nothing, for over a picture."""
    import skia

    surface = skia.Surface.MakeRasterN32Premul(WIDTH, HEIGHT)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    # Soft and dark behind the letters, so they can be read on any picture.
    shade = skia.GradientShader.MakeLinear(
        [skia.Point(0, 0), skia.Point(0, HEIGHT * 0.5)],
        [skia.Color(0, 0, 0, 120), skia.Color(0, 0, 0, 110), skia.Color(0, 0, 0, 0)],
        [0, 0.55, 1],
    )
    canvas.drawRect(skia.Rect.MakeWH(WIDTH, HEIGHT * 0.5), skia.Paint(Shader=shade, Dither=True))
    y = _write(canvas, lines[0], 300, 118, 2, "Archivo-Bold.ttf", skia.ColorWHITE)
    bar = skia.Rect.MakeXYWH(WIDTH / 2 - 70, y + 24, 140, 10)
    canvas.drawRoundRect(bar, 5, 5, skia.Paint(AntiAlias=True, Color=accent))
    if len(lines) > 1 and lines[1]:
        _write(canvas, lines[1], y + 62, 54, 2, "Archivo-Regular.ttf", skia.ColorWHITE)
    return _save(surface, target)


def title_card(text: str, colours: tuple[int, int, int], target: Path) -> Path:
    """Instead of a picture that nobody has: the words, in the colours of the video."""
    import skia

    first, second, accent = colours
    surface = skia.Surface.MakeRasterN32Premul(WIDTH, HEIGHT)
    canvas = surface.getCanvas()
    shader = skia.GradientShader.MakeLinear(
        [skia.Point(0, 0), skia.Point(WIDTH, HEIGHT)], [first, second]
    )
    canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
    glow = skia.GradientShader.MakeRadial(
        skia.Point(WIDTH * 0.8, HEIGHT * 0.15),
        900,
        [(accent & 0x00FFFFFF) | 0x38000000, accent & 0x00FFFFFF],
    )
    canvas.drawPaint(skia.Paint(Shader=glow, Dither=True))
    canvas.drawRoundRect(
        skia.Rect.MakeXYWH(90, 430, 140, 12), 6, 6, skia.Paint(AntiAlias=True, Color=accent)
    )
    _write(canvas, text, 480, 104, 5, "Archivo-Bold.ttf", skia.ColorWHITE, left=90)
    return _save(surface, target)


def _write(  # type: ignore[no-untyped-def]
    canvas, text: str, top: float, size: float, most: int, font: str, colour: int,
    *, left: float | None = None,
) -> float:  # fmt: skip
    """Write in at most ``most`` lines, smaller when it has to. Returns where it ends."""
    import skia

    text = " ".join(text.split())
    face = skia.Typeface.MakeFromFile(str(_FONTS / font))
    if not all(face.unicharToGlyph(ord(c)) for c in text if not c.isspace()):
        # A name in another script: whatever the computer has for it.
        odd = next(c for c in text if not c.isspace() and not face.unicharToGlyph(ord(c)))
        style = skia.FontStyle.Bold()
        other = skia.FontMgr().matchFamilyStyleCharacter("", style, [], ord(odd))
        face = other or face
    room = WIDTH - 2 * 90
    while True:
        letters = skia.Font(face, size)
        letters.setSubpixel(True)
        lines: list[str] = []
        for word in text.split():
            joined = f"{lines[-1]} {word}" if lines else word
            if lines and letters.measureText(joined) <= room:
                lines[-1] = joined
            else:
                lines.append(word)
        wide = max((letters.measureText(line) for line in lines), default=0)
        if (len(lines) <= most and wide <= room) or size < 30:
            break
        size *= 0.92
    blur = skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 9)
    dark = skia.Paint(AntiAlias=True, Color=skia.Color(0, 0, 0, 130), MaskFilter=blur)
    y = top
    for line in lines[:most]:
        y += size * 1.06
        x = left if left is not None else (WIDTH - letters.measureText(line)) / 2
        canvas.drawString(line, x, y + 4, letters, dark)
        canvas.drawString(line, x, y, letters, skia.Paint(AntiAlias=True, Color=colour))
    return y + size * 0.2


def _save(surface, target: Path) -> Path:  # type: ignore[no-untyped-def]
    import skia

    data = surface.makeImageSnapshot().encodeToData(skia.kPNG, 100)
    target.write_bytes(bytes(data))
    return target
