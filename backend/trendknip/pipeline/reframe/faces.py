"""Which faces are where, in frames sampled from a video.

Landmarks rather than plain detection boxes, for two reasons: eye positions give
the headroom rule something real to anchor to, and lip landmarks give a
mouth-aspect ratio whose variance over time is the cheapest usable
active-speaker signal.
"""

from __future__ import annotations

import contextlib
import logging
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import islice
from pathlib import Path

import numpy as np

from ... import models
from ...errors import JobCancelled
from .. import ffmpeg
from .landmarker import Face, FaceLandmarker

log = logging.getLogger(__name__)

#: Frames per second to sample. Faces don't move fast enough to justify more,
#: and the crop path is smoothed anyway — this is the main cost lever in the
#: whole reframe stage.
DEFAULT_SAMPLE_FPS = 5.0

#: Longest side of the frames to look at. Enough for the smallest face that is found.
MAX_IMAGE_SIDE = 960

#: The detector shrinks every image to 128 pixels, where a person at a normal distance
#: is too small to see. It therefore gets overlapping squares instead of whole frames:
#: first as large as the frame allows, then smaller. As fractions of the short side.
SQUARES = (1.0, 0.6)

#: Only the largest faces are looked at. With more people than this in view, nobody can
#: tell from a small picture who speaks.
MAX_FACES = 6

# Canonical FaceMesh landmark indices.
_UPPER_INNER_LIP = 13
_LOWER_INNER_LIP = 14
_LEFT_MOUTH_CORNER = 61
_RIGHT_MOUTH_CORNER = 291
_EYE_LANDMARKS = [33, 133, 362, 263]


@dataclass
class FaceObservation:
    """One face seen at one moment, in source-pixel coordinates."""

    t: float
    cx: float
    cy: float
    width: float
    height: float
    #: Vertical position of the eye line — what the headroom rule aligns.
    eye_y: float
    #: Mouth aspect ratio: opening height over mouth width.
    mar: float

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def left(self) -> float:
        return self.cx - self.width / 2

    @property
    def right(self) -> float:
        return self.cx + self.width / 2

    @property
    def top(self) -> float:
        return self.cy - self.height / 2

    @property
    def bottom(self) -> float:
        return self.cy + self.height / 2

    def placed(self, t: float, scale: float) -> FaceObservation:
        """At a moment in the clip, with every size multiplied by ``scale``."""
        return replace(
            self,
            t=t,
            cx=self.cx * scale,
            cy=self.cy * scale,
            width=self.width * scale,
            height=self.height * scale,
            eye_y=self.eye_y * scale,
        )

    def iou(self, other: FaceObservation) -> float:
        overlap_w = max(0.0, min(self.right, other.right) - max(self.left, other.left))
        overlap_h = max(0.0, min(self.bottom, other.bottom) - max(self.top, other.top))
        intersection = overlap_w * overlap_h
        if intersection <= 0:
            return 0.0
        union = self.area + other.area - intersection
        return intersection / union if union else 0.0


class FaceDetectionUnavailable(RuntimeError):
    """Face detection could not run; the caller should fall back to a centre crop."""


def sample_faces(
    video: Path,
    *,
    start_s: float,
    end_s: float,
    width: int,
    height: int,
    sample_fps: float = DEFAULT_SAMPLE_FPS,
    cancelled: Callable[[], bool] | None = None,
) -> list[FaceObservation]:
    """Sample the video and return every face observed, in clip-relative time.

    ``width`` and ``height`` are those of the displayed video; positions are in that space.
    """
    try:
        landmarker = FaceLandmarker(models.ensure(models.FACE_LANDMARKER.id, cancelled=cancelled))
    except JobCancelled as exc:
        raise ffmpeg.Cancelled("Cancelled.") from exc
    except Exception as exc:
        # No internet for the model, a damaged file, or a missing system library.
        raise FaceDetectionUnavailable(f"{type(exc).__name__}: {exc}") from exc

    shrink = min(1.0, MAX_IMAGE_SIDE / max(width, height))
    frames = ffmpeg.read_frames(
        video,
        start_s=start_s,
        end_s=end_s,
        fps=sample_fps,
        width=max(2, round(width * shrink)),
        height=max(2, round(height * shrink)),
    )
    observations: list[FaceObservation] = []
    sizes = list(SQUARES)
    with contextlib.closing(frames):
        for timestamp, frame in frames:
            if cancelled is not None and cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            for size in sizes:
                if found := _faces_in_squares(frame, size, landmarker):
                    observations += [face.placed(timestamp, 1 / shrink) for face in found]
                    # The next frame most likely needs the same size, so start there.
                    sizes = [size, *(other for other in SQUARES if other != size)]
                    break

    log.info("Sampled %d face observations.", len(observations))
    return observations


def _faces_in_squares(
    frame: np.ndarray, size: float, landmarker: FaceLandmarker
) -> list[FaceObservation]:
    """Look in overlapping squares and return every face once, in pixels of the frame."""
    height, width = frame.shape[:2]
    side = round(min(width, height) * size)
    found: list[tuple[float, Face]] = []
    for top in _offsets(height, side):
        for left in _offsets(width, side):
            for face in landmarker.find(frame[top : top + side, left : left + side]):
                room = min(*face.box[:2], *(side - face.box[2:]))
                found.append((float(room), face.moved(left, top)))

    # A face in two squares: keep the one furthest from an edge, which sees all of it.
    unique: list[Face] = []
    for _, face in sorted(found, key=lambda item: item[0], reverse=True):
        if not any(_is_same(face, other) for other in unique):
            unique.append(face)

    # The slow part, so only once per face and not for a whole audience.
    unique.sort(key=lambda face: face.width, reverse=True)
    points = (landmarker.landmarks(frame, face) for face in unique)
    return [_to_observation(p) for p in islice((p for p in points if p is not None), MAX_FACES)]


def _is_same(face: Face, other: Face) -> bool:
    distance = math.hypot(*(face.centre - other.centre))
    return distance <= max(face.width, other.width) / 2


def _offsets(length: int, side: int) -> list[int]:
    """Where squares start so that neighbours overlap by at least half."""
    steps = math.ceil((length - side) / (side / 2))
    return [round(i * (length - side) / steps) for i in range(steps + 1)] if steps else [0]


def _to_observation(points: np.ndarray) -> FaceObservation:
    left, top = points.min(axis=0)
    right, bottom = points.max(axis=0)
    return FaceObservation(
        t=0.0,
        cx=float(left + right) / 2,
        cy=float(top + bottom) / 2,
        width=float(right - left),
        height=float(bottom - top),
        eye_y=float(points[_EYE_LANDMARKS, 1].mean()),
        mar=_mouth_aspect_ratio(points),
    )


def _mouth_aspect_ratio(points: np.ndarray) -> float:
    """Mouth opening height divided by mouth width.

    Normalising by mouth width makes the value comparable between a face close
    to camera and one further away, which matters when comparing two people in
    the same frame.
    """
    opening = abs(points[_LOWER_INNER_LIP, 1] - points[_UPPER_INNER_LIP, 1])
    width = abs(points[_RIGHT_MOUTH_CORNER, 0] - points[_LEFT_MOUTH_CORNER, 0])
    return float(opening / width) if width > 1 else 0.0
