"""Crop path representation and rendering to ffmpeg expressions.

A crop path is a list of :class:`CropSegment`, one per shot. A segment either shows a
crop window, which may pan, or the whole frame over a blurred background (``fit``).
All windows of one path have the same size, because they come from the same source
and ratio.

The render never cuts the video into pieces: a position over time and an overlay that
switches on and off leave every timestamp alone, so picture and sound cannot drift.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from ... import files

#: Movement below this many pixels is not worth a keyframe.
KEYFRAME_EPSILON_PX = 1.0


class Strategy(StrEnum):
    """How a shot was framed.

    Recorded per segment so the review UI can explain a framing decision, and so
    regression tests can assert on strategy rather than raw pixels.
    """

    #: One clear subject; crop follows them, or locks if they barely move.
    TRACK = "track"
    #: Several faces with no clear active speaker; frame wide enough to hold them.
    WIDE = "wide"
    #: No usable face; centre crop.
    GENERAL = "general"


@dataclass
class CropKeyframe:
    """Top-left corner of the crop window at time ``t`` (clip-relative seconds).

    The window moves in a straight line to the next keyframe and holds still before
    the first and after the last one.
    """

    t: float
    x: float
    y: float


@dataclass
class CropSegment:
    start_s: float
    end_s: float
    width: int
    height: int
    keyframes: list[CropKeyframe] = field(default_factory=list)
    strategy: Strategy = Strategy.GENERAL
    #: Fit the whole source frame into the output instead of cropping, filling
    #: the remainder with a blurred copy. Used when the subjects are spread
    #: wider than any crop of the target ratio can hold — cropping there would
    #: cut someone out of frame, which the acceptance bar forbids.
    fit: bool = False

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def is_static(self) -> bool:
        """True when the crop never moves, allowing a constant-value expression."""
        if len(self.keyframes) <= 1:
            return True
        first = self.keyframes[0]
        return all(
            abs(k.x - first.x) < KEYFRAME_EPSILON_PX and abs(k.y - first.y) < KEYFRAME_EPSILON_PX
            for k in self.keyframes
        )


@dataclass
class CropPath:
    """The full crop plan for one clip."""

    source_width: int
    source_height: int
    segments: list[CropSegment] = field(default_factory=list)
    #: Why this is not the framing that was asked for: "faces_unavailable" (docs/API.md).
    warning: str | None = None
    #: Between which heights the faces are for most of the clip, as fractions of the
    #: frame. None without faces, or when nobody looked for them.
    faces: tuple[float, float] | None = None

    @property
    def duration_s(self) -> float:
        return self.segments[-1].end_s if self.segments else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_width": self.source_width,
            "source_height": self.source_height,
            "segments": [{**asdict(s), "strategy": s.strategy.value} for s in self.segments],
            "warning": self.warning,
            "faces": self.faces,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CropPath:
        segments = []
        for raw in data.get("segments", []):
            keyframes = [CropKeyframe(**k) for k in raw.get("keyframes", [])]
            segments.append(
                CropSegment(
                    start_s=raw["start_s"],
                    end_s=raw["end_s"],
                    width=raw["width"],
                    height=raw["height"],
                    keyframes=keyframes,
                    strategy=Strategy(raw.get("strategy", "general")),
                    fit=raw.get("fit", False),
                )
            )
        return cls(
            source_width=data["source_width"],
            source_height=data["source_height"],
            segments=segments,
            faces=(faces[0], faces[1]) if (faces := data.get("faces")) else None,
        )

    def save(self, path: Path) -> Path:
        files.write_text(path, json.dumps(self.to_dict()))
        return path

    @classmethod
    def load(cls, path: Path) -> CropPath:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# --------------------------------------------------------------------------
# Construction helpers
# --------------------------------------------------------------------------


def target_crop_size(
    source_width: int, source_height: int, aspect_w: int, aspect_h: int
) -> tuple[int, int]:
    """Largest window of the target aspect ratio that fits inside the source.

    Dimensions are forced even, because H.264 with yuv420p chroma subsampling
    requires it and an odd value fails the encode.
    """
    target_ratio = aspect_w / aspect_h
    source_ratio = source_width / source_height

    if source_ratio > target_ratio:
        # Source is wider than the target: full height, cropped width.
        height = source_height
        width = round(height * target_ratio)
    else:
        width = source_width
        height = round(width / target_ratio)

    width = min(source_width, width - (width % 2))
    height = min(source_height, height - (height % 2))
    return max(2, width), max(2, height)


def centre_crop(
    source_width: int,
    source_height: int,
    duration_s: float,
    *,
    aspect_w: int = 9,
    aspect_h: int = 16,
) -> CropPath:
    """Build a static centred crop path."""
    width, height = target_crop_size(source_width, source_height, aspect_w, aspect_h)
    x = (source_width - width) / 2
    y = (source_height - height) / 2

    return CropPath(
        source_width=source_width,
        source_height=source_height,
        segments=[
            CropSegment(
                start_s=0.0,
                end_s=duration_s,
                width=width,
                height=height,
                keyframes=[CropKeyframe(t=0.0, x=x, y=y)],
                strategy=Strategy.GENERAL,
            )
        ],
    )


def decimate(keyframes: list[CropKeyframe]) -> list[CropKeyframe]:
    """Drop keyframes that lie on the line between the ones that stay.

    Ramer-Douglas-Peucker: no dropped keyframe is further than
    :data:`KEYFRAME_EPSILON_PX` from the simplified path.
    """
    if len(keyframes) <= 2:
        return list(keyframes)

    first, last = keyframes[0], keyframes[-1]

    def distance(frame: CropKeyframe) -> float:
        ratio = (frame.t - first.t) / (last.t - first.t)
        return max(
            abs(frame.x - first.x - (last.x - first.x) * ratio),
            abs(frame.y - first.y - (last.y - first.y) * ratio),
        )

    index = max(range(1, len(keyframes) - 1), key=lambda i: distance(keyframes[i]))
    if distance(keyframes[index]) <= KEYFRAME_EPSILON_PX:
        return [first, last]
    return decimate(keyframes[: index + 1])[:-1] + decimate(keyframes[index:])


# --------------------------------------------------------------------------
# ffmpeg expressions
# --------------------------------------------------------------------------

#: Switch a moment before the first frame of a shot, so rounding of timestamps can
#: never show that frame with the framing of the previous shot.
SWITCH_EARLY_S = 0.002


@dataclass
class _Piece:
    """From ``start`` on, the value is ``base + slope * (t - origin)``."""

    start: float
    base: float
    slope: float = 0.0
    origin: float = 0.0

    def __str__(self) -> str:
        if not self.slope:
            return f"{self.base:.4f}"
        return f"({self.base:.2f}+{self.slope:.6f}*(t-{self.origin:.4f}))"


def step_expression(steps: list[tuple[float, float]], *, variable: str = "t") -> str:
    """A value that changes at the given times: ``(from when, value)``, in order."""
    return _expression([_Piece(start, value) for start, value in steps], variable)


def _expression(pieces: list[_Piece], variable: str = "t") -> str:
    """Choose the piece for time ``t``.

    A balanced tree, because ffmpeg refuses expressions nested deeper than 100 levels.
    """
    if len(pieces) == 1:
        return str(pieces[0])
    middle = len(pieces) // 2
    left, right = pieces[:middle], pieces[middle:]
    first, rest = _expression(left, variable), _expression(right, variable)
    return f"if(lt({variable},{right[0].start:.4f}),{first},{rest})"


def position_expression(path: CropPath, axis: str, *, scale: float = 1.0) -> str:
    """The left (``x``) or top (``y``) edge of the crop window over time."""
    pieces: list[_Piece] = []
    for segment in path.segments:
        start = max(0.0, segment.start_s - SWITCH_EARLY_S)
        frames = [(k.t, getattr(k, axis) * scale) for k in segment.keyframes]
        if segment.fit or segment.is_static:
            pieces.append(_Piece(start, frames[0][1]))
            continue
        if frames[0][0] > start:
            pieces.append(_Piece(start, frames[0][1]))
        for (t0, v0), (t1, v1) in zip(frames, frames[1:], strict=False):
            pieces.append(_Piece(max(t0, start), v0, (v1 - v0) / (t1 - t0), t0))
        if frames[-1][0] < segment.end_s:
            pieces.append(_Piece(*frames[-1]))
    return _expression(pieces)


def fit_expression(path: CropPath) -> str:
    """1 while the whole frame is shown, 0 while it is cropped."""
    return _expression(
        [
            _Piece(max(0.0, segment.start_s - SWITCH_EARLY_S), float(segment.fit))
            for segment in path.segments
        ]
    )
