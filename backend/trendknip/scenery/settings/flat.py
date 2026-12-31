"""Pictures without depth: silhouettes on hills, a wet window, and words."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import skia

from ..base import Setting
from ..figures import WHITE
from ..look import HEIGHT, WIDTH, Rgb, colour, glow, mix, rgb, sky
from .outside import rain, snow

FONT = Path(__file__).parents[2] / "assets" / "fonts" / "Archivo-Bold.ttf"


def _ridge(rng: np.random.Generator, base: float, high: float, rough: float) -> np.ndarray:
    """The outline of a hill that repeats after three screens."""
    x = np.linspace(0, 2 * np.pi, 3 * WIDTH // 12, endpoint=False)
    y = np.zeros_like(x)
    for wave in range(1, 9):
        y += np.sin(x * wave * rough + rng.random() * 6.28) / wave**1.15
    return base - high * (y - y.min()) / np.ptp(y)


class Hills(Setting):
    name = "hills"
    description = "silhouettes of one or two people on a hill under a large moon or sun, quiet and wide"

    def prepare(self) -> None:
        rng = self.rng
        self.layers = []
        for i in range(5):
            line = _ridge(rng, HEIGHT * (0.66 + i * 0.085), HEIGHT * (0.17 - i * 0.022), (2, 2, 1, 1, 1)[i])
            trees = [(rng.uniform(0, 3 * WIDTH), rng.uniform(0.5, 1.15)) for _ in range((0, 26, 20, 12, 0)[i])]
            self.layers.append((line, trees))
        self.sun = (WIDTH * rng.uniform(0.3, 0.7), HEIGHT * rng.uniform(0.27, 0.34), rng.uniform(170, 235))
        self.craters = rng.random((9, 3))
        self.way = float(rng.choice((-1, 1)))
        self.birds = rng.random((7, 3))
        self.flakes = rng.random((150, 4))
        self.count = max(1, min(3, self.details.people))
        self.heights = self.cast.uniform(0.86, 1.08, 4)
        self.styles = self.cast.integers(0, 3, 4)
        self.mist = rng.random(5) * 6

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        sky(canvas, look, HEIGHT * 0.78)
        x, y, r = self.sun
        y += 46 * t / max(self.duration_s, 6)
        light = mix(look.sun, WHITE, 0.45)
        glow(canvas, x, y, r * 4.2, look.sun, 0.55)
        canvas.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Color=colour(light)))
        if look.dark:
            for a, b, size in self.craters:
                angle, off = a * 6.28, b**0.5 * r * 0.75
                canvas.drawCircle(x + np.cos(angle) * off, y + np.sin(angle) * off, r * (0.05 + 0.13 * size),
                                  skia.Paint(AntiAlias=True, Color=colour(mix(light, look.sky_low, 0.28), 0.7)))  # fmt: skip
        for a, b, size in self.birds:
            bx = (a * 1.4 * WIDTH + self.way * t * (32 + 22 * size)) % (1.3 * WIDTH) - 0.15 * WIDTH
            by, s = HEIGHT * (0.12 + 0.24 * b), 13 + 15 * size
            flap = np.sin(t * 6 + a * 20) * s * 0.7
            path = skia.Path()
            path.moveTo(bx - s, by - flap)
            path.quadTo(bx - s * 0.4, by - s * 0.5, bx, by)
            path.quadTo(bx + s * 0.4, by - s * 0.5, bx + s, by - flap)
            canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=4, Color=colour(look.sky_top * 0.5)))
        near = mix(look.sky_top * 0.32, rgb("0d0f1f"), 0.45)
        for i, (line, trees) in enumerate(self.layers):
            value = mix(mix(look.haze, look.sky_low, 0.3), near, (0.16, 0.36, 0.58, 0.8, 1.0)[i])
            shift = 300 + self.way * t * (4, 9, 17, 28, 44)[i]
            self._layer(canvas, line, trees, shift, value, i)
            if i < 4:
                self._mist(canvas, HEIGHT * (0.72 + i * 0.07), t, i)
        self._people(canvas, t, near)
        if self.details.rain:
            rain(canvas, self.flakes, t, mix(look.sky_low, WHITE, 0.5))
        if self.details.snow:
            snow(canvas, self.flakes, t)

    def _ground(self, line: np.ndarray, x: float | np.ndarray) -> Any:
        return np.interp(np.asarray(x) % (3 * WIDTH), np.arange(len(line) + 1) * 12, np.append(line, line[0]))

    def _layer(self, canvas: Any, line: np.ndarray, trees: list[tuple[float, float]], shift: float, value: Rgb, i: int) -> None:
        across = np.arange(-12, WIDTH + 24, 12)
        heights = self._ground(line, across + shift)
        path = skia.Path()
        path.moveTo(-12, HEIGHT + 10)
        for x, y in zip(across.tolist(), heights.tolist(), strict=True):
            path.lineTo(x, y)
        path.lineTo(WIDTH + 24, HEIGHT + 10)
        path.close()
        for place, size in trees:
            x = (place - shift) % (3 * WIDTH) - 100
            if x < WIDTH + 100:
                y, s = float(self._ground(line, x + shift)) + 8, size * (34 + i * 26)
                for k in range(4):
                    w, top = s * (0.62 - k * 0.12), y - s * (0.42 + k * 0.42)
                    path.addPoly([skia.Point(x - w, top + s * 0.36), skia.Point(x, top - s * 0.42), skia.Point(x + w, top + s * 0.36)], True)
                path.addRect(skia.Rect.MakeXYWH(x - s * 0.07, y - s * 0.2, s * 0.14, s * 0.3))
        path.setFillType(skia.PathFillType.kWinding)
        low = mix(value, self.look.haze, 0.18 if i < 4 else 0.0)
        shader = skia.GradientShader.MakeLinear([skia.Point(0, HEIGHT * 0.55), skia.Point(0, HEIGHT)], [colour(value), colour(low)])
        canvas.drawPath(path, skia.Paint(AntiAlias=True, Shader=shader))

    def _mist(self, canvas: Any, y: float, t: float, i: int) -> None:
        shift = 160 * np.sin(t * 0.12 + self.mist[i])
        shader = skia.GradientShader.MakeRadial(
            skia.Point(0, 0), 1, [colour(self.look.haze, 0.42), colour(self.look.haze, 0)])  # fmt: skip
        canvas.save()
        canvas.translate(WIDTH / 2 + shift, y)
        canvas.scale(1000, 130)
        canvas.drawCircle(0, 0, 1, skia.Paint(Shader=shader))
        canvas.restore()

    def _people(self, canvas: Any, t: float, value: Rgb) -> None:
        line = self.layers[4][0]
        shift = 300 + self.way * t * 44
        paint = skia.Paint(AntiAlias=True, Color=colour(value))
        limb = skia.Paint(AntiAlias=True, Color=colour(value), Style=skia.Paint.kStroke_Style, StrokeWidth=30, StrokeCap=skia.Paint.kRound_Cap)
        for i in range(self.count):
            x = WIDTH * 0.5 + (i - (self.count - 1) / 2) * 190
            y = float(self._ground(line, x + shift)) + 10
            size = float(self.heights[i])
            step = np.sin(t * 5 + i * 1.7)
            canvas.save()
            canvas.translate(x, y - 6 * abs(np.cos(t * 5 + i * 1.7)))
            canvas.scale(self.way * size, size)
            for s in (-1, 1):
                canvas.drawLine(0, -130, s * step * 42, -12, limb)
                canvas.drawLine(0, -232, -s * step * 40 + 4, -150, limb)
            canvas.drawRoundRect(skia.Rect.MakeXYWH(-34, -258, 68, 142), 26, 26, paint)
            canvas.drawRoundRect(skia.Rect.MakeXYWH(-44, -352, 90, 88), 24, 24, paint)
            if self.styles[i] == 1:
                canvas.drawRoundRect(skia.Rect.MakeXYWH(-54, -350, 46, 150), 18, 18, paint)
            elif self.styles[i] == 2:
                canvas.drawRoundRect(skia.Rect.MakeXYWH(-46, -366, 94, 34), 12, 12, paint)
                canvas.drawRect(skia.Rect.MakeXYWH(30, -346, 44, 13), paint)
            else:
                canvas.drawRoundRect(skia.Rect.MakeXYWH(-66, -246, 46, 96), 16, 16, paint)
            canvas.restore()


class Window(Setting):
    name = "window"
    description = "rain runs down a window, with soft city lights behind it"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        self.lights = [(rng.uniform(-80, WIDTH + 80), HEIGHT * (0.18 + 0.7 * rng.beta(2, 2)), rng.uniform(34, 125),
                        look.accents[int(rng.integers(len(look.accents)))] if rng.random() < 0.55 else rgb("ffcf8a"),
                        rng.uniform(0, 6)) for _ in range(46)]  # fmt: skip
        self.beads = rng.random((330, 4))
        self.runs = [(rng.uniform(20, WIDTH - 20), rng.random(), rng.uniform(0.05, 0.2), rng.uniform(9, 19), rng.uniform(0, 6)) for _ in range(26)]
        self.skyline = rng.uniform(0.3, 1, 12)

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        top = mix(look.sky_top, rgb("0a1024"), 0.55)
        low = mix(look.sky_low, rgb("141a35"), 0.5)
        shader = skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, HEIGHT)], [colour(top), colour(low), colour(top)], [0, 0.6, 1])
        canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
        blur = skia.Paint(AntiAlias=True, Color=colour(top * 0.6, 0.75), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 16))
        for i, high in enumerate(self.skyline):
            canvas.drawRect(skia.Rect.MakeXYWH(i * 95 - 30, HEIGHT * (0.86 - 0.5 * high), 84, HEIGHT), blur)
        paint = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus)
        for x, y, r, value, luck in self.lights:
            x = (x + self.look.sun[0] * 9 * t * (0.6 + r / 120)) % (WIDTH + 240) - 120
            bright = 0.24 + 0.1 * np.sin(t * 0.9 + luck)
            paint.setShader(skia.GradientShader.MakeRadial(
                skia.Point(x, y), r, [colour(value, bright), colour(value, bright * 0.85), colour(value, bright * 1.35), colour(value, 0)],
                [0, 0.8, 0.94, 1]))  # fmt: skip
            canvas.drawCircle(x, y, r, paint)
        for x, y, size, luck in self.beads:
            self._drop(canvas, x * WIDTH, y * HEIGHT, 3 + 10 * size**2.5, 1.0 + 0.2 * luck, 0.75)
        for x, begin, speed, r, luck in self.runs:
            # Drops wait, and then run on.
            fall = begin + speed * (t + 0.55 * np.sin(t * 1.3 + luck))
            y = (fall % 1.25 - 0.12) * HEIGHT
            way = [(x + 7 * np.sin(q * 0.018 + luck), q) for q in np.arange(y - 330, y, 22)]
            for n, (px, py) in enumerate(way):
                part = n / len(way)
                canvas.drawCircle(px, py, r * (0.16 + 0.55 * part), skia.Paint(AntiAlias=True, Color=skia.Color(255, 255, 255, int(5 + 24 * part))))
            self._drop(canvas, way[-1][0], y, r, 1.35, 1)

    def _drop(self, canvas: Any, x: float, y: float, r: float, long: float, strength: float) -> None:
        box = skia.Rect.MakeXYWH(x - r, y - r * long, 2 * r, 2 * r * long)
        # A drop shows the world upside down: light below, dark above.
        shader = skia.GradientShader.MakeLinear(
            [skia.Point(x, y - r * long), skia.Point(x, y + r * long)],
            [skia.Color(5, 8, 25, int(130 * strength)), colour(mix(self.look.sky_low, WHITE, 0.6), 0.55 * strength)])  # fmt: skip
        canvas.drawOval(box, skia.Paint(AntiAlias=True, Shader=shader))
        if r > 5:
            canvas.drawCircle(x - r * 0.32, y - r * long * 0.42, r * 0.2, skia.Paint(AntiAlias=True, Color=skia.Color(255, 255, 255, int(220 * strength))))


class Words(Setting):
    name = "words"
    description = "a few large words on a colourful moving background, for a question or an important sentence"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        accents = [look.accents[i] for i in rng.permutation(len(look.accents))]
        self.back, self.second = mix(accents[0], look.sky_top, 0.35), accents[1]
        self.third = accents[2]
        self.shapes = [(rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), rng.uniform(60, 330), int(rng.integers(3)),
                        accents[int(rng.integers(len(accents)))], rng.uniform(-1, 1), rng.uniform(0, 6)) for _ in range(15)]  # fmt: skip
        self.face = skia.Typeface.MakeFromFile(str(FONT))
        self.lines = _lines(self.details.words, self.face)

    def draw(self, canvas: Any, t: float) -> None:
        shader = skia.GradientShader.MakeLinear(
            [skia.Point(0, 0), skia.Point(WIDTH, HEIGHT)], [colour(self.back), colour(mix(self.back, self.second, 0.5))])  # fmt: skip
        canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
        for x, y, size, kind, value, speed, luck in self.shapes:
            canvas.save()
            canvas.translate(x + 40 * np.sin(t * 0.6 + luck), (y - t * 46 * (0.5 + abs(speed))) % (HEIGHT + 700) - 350)
            canvas.rotate(luck * 57 + t * 24 * speed)
            paint = skia.Paint(AntiAlias=True, Color=colour(value, 0.42))
            if kind == 0:
                canvas.drawRoundRect(skia.Rect.MakeXYWH(-size / 2, -size / 2, size, size), size * 0.16, size * 0.16, paint)
            else:
                paint.setStyle(skia.Paint.kStroke_Style)
                paint.setStrokeWidth(size * 0.17)
                if kind == 1:
                    canvas.drawCircle(0, 0, size / 2, paint)
                else:
                    paint.setStrokeCap(skia.Paint.kRound_Cap)
                    canvas.drawLine(-size * 0.6, 0, size * 0.6, 0, paint)
            canvas.restore()
        if not self.lines:
            return
        high = sum(size * 1.02 for _, size in self.lines)
        y = HEIGHT * 0.42 - high / 2
        for i, (text, size) in enumerate(self.lines):
            font = skia.Font(self.face, size)
            font.setEdging(skia.Font.Edging.kSubpixelAntiAlias)
            wide = font.measureText(text)
            y += size * 1.02
            come = min(1.0, max(0.0, (t - i * 0.14) * 4.5))
            # Shoots a little too far and comes back.
            pop = 1 + 2.4 * (come - 1) ** 3 + 1.4 * (come - 1) ** 2
            canvas.save()
            canvas.translate(WIDTH / 2, y - size * 0.35)
            canvas.scale(pop * (1 + 0.012 * np.sin(t * 2.2 + i)), pop * (1 + 0.012 * np.sin(t * 2.2 + i)))
            canvas.rotate(-2.2 + 0.5 * np.sin(t * 1.4))
            left, base = -wide / 2, size * 0.35
            canvas.drawString(text, left + 9, base + 11, font, skia.Paint(AntiAlias=True, Color=colour(self.back * 0.25, 0.6)))
            value = self.third if i % 2 and _contrast(self.third, self.back) > 0.42 else WHITE
            canvas.drawString(text, left, base, font, skia.Paint(AntiAlias=True, Color=colour(value)))
            canvas.restore()


def _contrast(a: Rgb, b: Rgb) -> float:
    weights = np.array((0.3, 0.59, 0.11))
    return abs(float((a - b) @ weights))


def _lines(words: tuple[str, ...], face: Any) -> list[tuple[str, float]]:
    """At most five lines, each as large as fits."""
    lines: list[str] = []
    for word in words[:12]:
        word = word.upper()
        if lines and len(lines[-1]) + len(word) < 11:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    fitted = []
    for line in lines[:5]:
        wide = skia.Font(face, 100).measureText(line) or 1
        fitted.append((line, min(250.0, 100 * WIDTH * 0.84 / wide)))
    return fitted


