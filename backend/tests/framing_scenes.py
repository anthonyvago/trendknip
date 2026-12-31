"""Scenes with known face positions, and a score for how well they are framed.

Everything starts below the face detector: a scene says where every face really is, and
gives the framing what the detector would report five times per second, with its noise
and its gaps. The score compares the resulting crop with the truth for every frame.

``uv run python tests/framing_scenes.py`` prints the table that is in docs/FRAMING.md.
"""

from __future__ import annotations

import math
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

import numpy as np

from trendknip.pipeline import reframe
from trendknip.pipeline.reframe import build_crop_path, pictures, scenes
from trendknip.pipeline.reframe.croppath import CropPath, CropSegment
from trendknip.pipeline.reframe.faces import FaceObservation
from trendknip.pipeline.reframe.looking import Seen

DETECTOR_FPS = 5
VIDEO_FPS = 30

HD = (1920, 1080)
UHD = (3840, 2160)
SMALL = (1280, 720)
PORTRAIT = (1080, 1920)

Position = Callable[[float], tuple[float, float] | None]


@dataclass
class Person:
    """Positions and sizes are fractions of the frame's width and height."""

    where: Position
    speaks: Callable[[float], bool] = lambda t: True
    #: Width of the face as a fraction of the shortest side of the frame.
    size: float = 0.17
    #: The detector misses a face in profile, while everyone else still sees it.
    detected: Callable[[float], bool] = lambda t: True
    #: The mouth seems to move when the head does, without a word being said.
    restless: bool = False
    #: Not a person but a picture of one.
    photo: bool = False


@dataclass
class Scene:
    people: list[Person]
    size: tuple[int, int] = HD
    duration_s: float = 14.0
    cuts: list[float] = field(default_factory=list)
    aspect: tuple[int, int] = (9, 16)
    #: Most times the picture may start to move.
    max_starts: int = 0
    #: Changes of framing within a shot, and the share of the time that everyone may be shown
    #: small because it is not clear who to choose.
    max_jumps: int = 0
    max_whole: float = 0
    #: Least share of the time that the speaker is completely in the picture.
    min_inside: float = 0.98
    #: The image at a moment, for scenes in which more than the faces counts. Such a slide
    #: has to be shown as a whole while nobody stands in front of it.
    image: Callable[[float], np.ndarray] | None = None
    slides: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Score:
    inside: float
    starts: int
    #: Highest acceleration, in crop widths per second squared.
    acceleration: float
    #: Shots whose first frame does not show the person it should.
    missed_cuts: int
    #: Changes of framing without a cut in the video.
    jumps: int
    #: Share of the time that the whole frame is shown, small and over a blur.
    whole: float


def at(x: float, y: float = 0.42) -> Position:
    return lambda t: (x, y)


def moving(*points: tuple[float, float], y: float = 0.42) -> Position:
    """Walk in a straight line from one ``(time, x)`` to the next, and stand still outside."""

    def where(t: float) -> tuple[float, float]:
        if t <= points[0][0]:
            return points[0][1], y
        for (t0, x0), (t1, x1) in zip(points, points[1:], strict=False):
            if t < t1:
                return x0 + (x1 - x0) * (t - t0) / (t1 - t0), y
        return points[-1][1], y

    return where


def swaying(x: float, by: float, hz: float = 0.25) -> Position:
    return lambda t: (x + by * math.sin(2 * math.pi * hz * t), 0.42)


def during(where: Position, *spans: tuple[float, float]) -> Position:
    return lambda t: where(t) if any(a <= t < b for a, b in spans) else None


def between(*spans: tuple[float, float]) -> Callable[[float], bool]:
    return lambda t: any(a <= t < b for a, b in spans)


def outside(*spans: tuple[float, float]) -> Callable[[float], bool]:
    return lambda t: not any(a <= t < b for a, b in spans)


def never(t: float) -> bool:
    return False


def slide(number: int = 0) -> np.ndarray:
    """Lines of dark blocks on an even background, as wide as the picture."""
    image = np.full((540, 960, 3), (246, 244, 238), dtype=np.uint8)
    image[40:80, 60 : 500 + 100 * (number % 3)] = (30, 40, 90)
    noise = np.random.default_rng(number)
    for line in range(7):
        at = 60
        for _ in range(11):
            width = int(noise.integers(30, 95))
            if at + width > 900:
                break
            image[140 + line * 50 : 162 + line * 50, at : at + width] = (40, 40, 40)
            at += width + 14
    return image


def film(number: int = 0, *, moved: float = 0.0) -> np.ndarray:
    """Something with many colours and soft edges that is not a slide. ``moved`` in pixels."""
    noise = np.random.default_rng(100 + number)
    ys, xs = np.mgrid[0:540, 0:960]
    image = np.zeros((540, 960, 3))
    for _ in range(9):
        x, y, size = noise.uniform(0, 960), noise.uniform(0, 540), noise.uniform(60, 260)
        near = np.exp(-(((xs - x - moved) / size) ** 2 + ((ys - y) / size) ** 2))
        image += near[..., None] * noise.uniform(-120, 200, 3)
    grain = np.random.default_rng(int(moved * 100) + 1).normal(0, 3, (540, 960, 1))
    return (image + 60 + xs[..., None] / 12 + grain).clip(0, 255).astype(np.uint8)


def fade(before: np.ndarray, after: np.ndarray, part: float) -> np.ndarray:
    part = min(1.0, max(0.0, part))
    return (before * (1.0 - part) + after * part).astype(np.uint8)


#: One shot after the other, with the speaker on the left and the right in turn.
_QUICK = [0.7, 1.2, 2.1, 2.6, 3.0, 4.2, 4.5, 5.6, 6.0, 7.5]
_EDGES = [0.0, *_QUICK, 9.0]
_SPANS = list(zip(_EDGES, _EDGES[1:], strict=False))

SCENES: dict[str, Scene] = {
    "still": Scene([Person(at(0.4))]),
    "sways": Scene([Person(swaying(0.5, 0.0104))], duration_s=20),
    "sways, 4K": Scene([Person(swaying(0.5, 0.0104))], UHD, 20),
    "sways, 720p": Scene([Person(swaying(0.5, 0.0104))], SMALL, 20),
    "leans over now and then": Scene(
        [Person(moving((3, 0.5), (3.5, 0.53), (5, 0.53), (5.5, 0.49), (9, 0.49), (9.6, 0.52)))]
    ),
    "walks": Scene([Person(moving((1.5, 0.16), (4.8, 0.85)))], duration_s=8, max_starts=1),
    "walks, 4K": Scene([Person(moving((1.5, 0.16), (4.8, 0.85)))], UHD, 8, max_starts=1),
    "walks slowly, 4K": Scene([Person(moving((0.5, 0.18), (5.5, 0.77)))], UHD, 8, max_starts=1),
    "walks, 720p": Scene([Person(moving((1.5, 0.16), (4.8, 0.85)))], SMALL, 8, max_starts=1),
    "walks up and down": Scene(
        [Person(moving((1, 0.2), (4, 0.8), (6, 0.8), (9, 0.2), (11, 0.2), (13, 0.6)))],
        duration_s=15,
        max_starts=2,
    ),
    "runs": Scene([Person(moving((2, 0.1), (3.6, 0.9)))], duration_s=6, max_starts=1),
    "runs, far away": Scene(
        [Person(moving((2, 0.13), (3.5, 0.87)), size=0.09)], duration_s=6, max_starts=1
    ),
    "close-up": Scene([Person(swaying(0.5, 0.02), size=0.36)]),
    "two take turns": Scene(
        [
            Person(at(0.25), between((0, 5), (9, 14))),
            Person(at(0.75), between((5, 9))),
        ],
        max_jumps=2,
        # Changing a third of a second late is how people cut too.
        min_inside=0.88,
    ),
    "two talk at once": Scene([Person(at(0.25)), Person(at(0.75))], max_whole=1),
    "two close together, square": Scene(
        [Person(at(0.38), between((0, 7))), Person(at(0.62), between((7, 14)))], aspect=(1, 1)
    ),
    "a listener is in view": Scene([Person(at(0.25)), Person(at(0.75), never)]),
    "quick cuts": Scene(
        [
            Person(during(at(0.2), *_SPANS[::2])),
            Person(during(at(0.8), *_SPANS[1::2])),
        ],
        duration_s=9,
        cuts=_QUICK,
        min_inside=1,
    ),
    "leftover of another shot": Scene(
        [Person(during(at(0.2), (0, 0.7))), Person(during(at(0.75), (0.7, 11)), never)],
        duration_s=11,
        cuts=[0.7],
        min_inside=1,
    ),
    "short insert": Scene(
        [Person(during(at(0.2), (0, 3), (3.6, 12))), Person(during(at(0.75), (3, 3.6)))],
        duration_s=12,
        cuts=[3, 3.6],
        min_inside=1,
    ),
    "someone passes by": Scene(
        [Person(at(0.75), never), Person(during(at(0.2), (5, 6)))],
        duration_s=12,
        min_inside=0.9,
    ),
    "a face in the background": Scene(
        [Person(at(0.3), outside((4, 6))), Person(at(0.9), between((4, 5)), size=0.05)],
        min_inside=0.92,
    ),
    "in profile for a moment": Scene(
        [Person(moving((2, 0.2), (7, 0.7)), detected=outside((4, 5.2)))],
        duration_s=10,
        max_starts=1,
    ),
    "in profile beside a listener": Scene(
        [Person(at(0.25), detected=outside((5, 6.2))), Person(at(0.75), never)]
    ),
    "the speaker leaves": Scene(
        [Person(during(at(0.2), (0, 6))), Person(at(0.75), between((8, 14)))], max_jumps=1
    ),
    "stands up, portrait to square": Scene(
        [Person(lambda t: (0.5, 0.62 - 0.35 * min(1, max(0, t - 4))))],
        PORTRAIT,
        10,
        aspect=(1, 1),
        max_starts=1,
    ),
    "a flash, while someone sways": Scene(
        [Person(swaying(0.5, 0.01, 0.05))], cuts=[6, 6.07], max_starts=0
    ),
    "nobody": Scene([], duration_s=5),
    "a helper bends down behind the speaker": Scene(
        [
            Person(at(0.45)),
            Person(during(at(0.75, 0.6), (4, 9), (14, 19)), never, size=0.2, restless=True),
        ],
        duration_s=30,
    ),
    "a hand before the face": Scene(
        [
            Person(at(0.25), detected=outside((4, 8.5))),
            Person(at(0.75), never),
        ],
        duration_s=15,
    ),
    "in profile for most of the shot": Scene(
        [Person(at(0.7), detected=between((11, 13)))], duration_s=14
    ),
    "somebody walks past an empty stage": Scene(
        [Person(during(moving((3, 0.1), (4.2, 0.3)), (3, 4.2)), never)],
        duration_s=16,
        # Nobody has to be shown for that second.
        min_inside=0.9,
    ),
    "a wide shot of a stage, nobody clearly talks": Scene(
        [
            Person(at(0.12), never, size=0.05),
            Person(during(at(0.6), (2, 3.6), (6, 7)), size=0.05),
        ],
        duration_s=9,
        max_whole=1,
    ),
    "a wide shot of a stage, one of two talks": Scene(
        [Person(at(0.25), size=0.06), Person(at(0.75), never, size=0.06)]
    ),
    "a slide with a photo of somebody": Scene(
        [Person(at(0.64), never, size=0.13, photo=True)],
        duration_s=6,
        image=lambda t: slide(),
        slides=[(0, 6)],
        max_whole=1,
    ),
    "a slide": Scene(
        [], duration_s=8, image=lambda t: slide(int(t / 4)), slides=[(0, 8)], max_whole=1
    ),
    "a slide, then the speaker": Scene(
        [Person(during(at(0.3), (5, 12)))],
        duration_s=12,
        cuts=[5],
        image=lambda t: slide() if t < 5 else film(moved=t * 9),
        slides=[(0, 5)],
        max_whole=0.45,
    ),
    "the speaker small in a corner of a slide": Scene(
        [Person(at(0.92, 0.12), size=0.07)],
        duration_s=8,
        image=lambda t: slide(int(t / 4)),
        slides=[(0, 8)],
        max_whole=1,
    ),
    "the speaker in front of a slide": Scene([Person(at(0.3))], image=lambda t: slide()),
    "one picture fades over into another": Scene(
        [Person(during(at(0.2), (0, 5.5))), Person(during(at(0.78), (5.5, 11)))],
        duration_s=11,
        # A cut halfway is all that is missing: the detector does not see it.
        max_jumps=1,
        image=lambda t: fade(film(1, moved=t * 6), film(2, moved=t * 6), t - 5),
        min_inside=0.97,
    ),
    "the speaker fades over into a slide": Scene(
        [Person(during(at(0.2), (0, 5.4)))],
        duration_s=11,
        max_jumps=1,
        image=lambda t: fade(film(1, moved=t * 6), slide(), t - 5),
        slides=[(5.7, 11)],
        max_whole=0.55,
        # The fade itself takes a second, in which either is fine.
        min_inside=0.96,
    ),
}

#: The picture must not jerk, whatever happens in it.
MAX_ACCELERATION = 2.0


def _boxes(scene: Scene, t: float) -> list[tuple[Person, tuple[float, float, float, float]]]:
    """Everyone in view, with left, top, right, and bottom of the face in pixels."""
    width, height = scene.size
    found = []
    for person in scene.people:
        if (place := person.where(t)) is not None:
            half = person.size * min(scene.size) / 2
            cx, cy = place[0] * width, place[1] * height
            found.append((person, (cx - half, cy - half * 1.3, cx + half, cy + half * 1.3)))
    return found


def observations(scene: Scene, seed: int = 1) -> list[FaceObservation]:
    """What the detector reports: a little off, and with a gap where it misses a face."""
    noise = random.Random(seed)
    result = []
    for index in range(math.ceil(scene.duration_s * DETECTOR_FPS)):
        t = index / DETECTOR_FPS
        for person, (left, top, right, bottom) in _boxes(scene, t):
            if not person.detected(t):
                continue
            size = right - left
            rough = 0.1 if person.photo else 1.0
            cy = (top + bottom) / 2 + noise.gauss(0, 0.01) * size * rough
            scale = noise.gauss(1, 0.02 * rough)
            result.append(
                FaceObservation(
                    t=t,
                    cx=(left + right) / 2 + noise.gauss(0, 0.01) * size * rough,
                    cy=cy,
                    width=size * scale,
                    height=(bottom - top) * scale,
                    eye_y=cy - 0.15 * size,
                    mar=noise.uniform(0.02, 0.5)
                    if person.speaks(t) or (person.restless and noise.random() < 0.9)
                    else abs(noise.gauss(0.03, 0.01 * rough)),
                )
            )
    return result


def frame(scene: Scene, seed: int = 1) -> CropPath:
    reader = pictures.Reader()
    times = [index / DETECTOR_FPS for index in range(math.ceil(scene.duration_s * DETECTOR_FPS))]
    images = [reader.read(t, scene.image(t)) for t in times] if scene.image else []
    cuts = sorted([*scene.cuts, *pictures.soft_cuts(images, scene.cuts)])
    seen = Seen(scenes.split_at_cuts(cuts, scene.duration_s), observations(scene, seed), images)
    with mock.patch.object(reframe, "look", lambda *_, **__: seen):
        return build_crop_path(
            Path("none.mp4"),
            start_s=0,
            end_s=scene.duration_s,
            source_size=scene.size,
            aspect=scene.aspect,
        )


def _position(segment: CropSegment, t: float) -> tuple[float, float]:
    frames = segment.keyframes
    if t <= frames[0].t:
        return frames[0].x, frames[0].y
    for a, b in zip(frames, frames[1:], strict=False):
        if t < b.t:
            part = (t - a.t) / (b.t - a.t)
            return a.x + (b.x - a.x) * part, a.y + (b.y - a.y) * part
    return frames[-1].x, frames[-1].y


def _segment(path: CropPath, t: float) -> CropSegment:
    return next((s for s in path.segments if t < s.end_s), path.segments[-1])


def _shows(path: CropPath, scene: Scene, t: float) -> bool:
    """Whether everyone who speaks is completely in the picture, or else anyone at all."""
    segment = _segment(path, t)
    if segment.fit:
        return True
    x, y = _position(segment, t)
    everyone = _boxes(scene, t)

    def inside(box: tuple[float, float, float, float]) -> bool:
        return (
            x - 1 <= box[0]
            and box[2] <= x + segment.width + 1
            and y - 1 <= box[1]
            and box[3] <= y + segment.height + 1
        )

    if any(a <= t < b for a, b in scene.slides):
        return False
    speaking = [inside(box) for person, box in everyone if person.speaks(t)]
    return all(speaking) if speaking else any(inside(b) for _, b in everyone) or not everyone


def score(scene: Scene, seed: int = 1) -> Score:
    path = frame(scene, seed)
    times = [index / VIDEO_FPS for index in range(int(scene.duration_s * VIDEO_FPS))]
    shown = [_shows(path, scene, t) for t in times]

    starts, acceleration = 0, 0.0
    step = 0.2
    for segment in path.segments:
        length = max(scene.size[0] - segment.width, scene.size[1] - segment.height) and min(
            segment.width, segment.height
        )
        if segment.fit or not length:
            continue
        count = round(segment.duration_s / step)
        places = [_position(segment, segment.start_s + i * step) for i in range(count + 1)]
        speeds = [math.dist(a, b) / step / length for a, b in zip(places, places[1:], strict=False)]
        # Slower than two percent of the picture per second looks like standing still.
        starts += sum(a < 0.02 <= b for a, b in zip([0.0, *speeds], speeds, strict=False))
        for a, b, c in zip(places, places[1:], places[2:], strict=False):
            change = math.dist((c[0] - b[0], c[1] - b[1]), (b[0] - a[0], b[1] - a[1]))
            acceleration = max(acceleration, change / step**2 / length)

    return Score(
        inside=sum(shown) / len(shown),
        starts=starts,
        acceleration=acceleration,
        missed_cuts=sum(not _shows(path, scene, cut + 1e-6) for cut in [0.0, *scene.cuts]),
        jumps=len(path.segments) - 1 - len(scene.cuts),
        whole=sum(s.duration_s for s in path.segments if s.fit) / scene.duration_s,
    )


def main() -> None:
    lines = [
        "| Scene | Inside | Starts | Acceleration | Missed cuts | Changes | Whole frame |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, scene in SCENES.items():
        s = score(scene)
        lines.append(
            f"| {name} | {s.inside:.0%} | {s.starts} | {s.acceleration:.1f} "
            f"| {s.missed_cuts} | {s.jumps} | {s.whole:.0%} |"
        )
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
