"""Which faces are where, in frames sampled from a video.

Landmarks rather than plain detection boxes, for two reasons: eye positions give
the headroom rule something real to anchor to, and lip landmarks give a
mouth-aspect ratio whose variance over time is the cheapest usable
active-speaker signal.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import islice

import numpy as np

from ... import models
from ...errors import JobCancelled
from .. import ffmpeg
from .landmarker import Face, FaceLandmarker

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

#: How many images may pass before looking everywhere again, with and without known faces.
LOOK_EVERY = 5
LOOK_EVERY_EMPTY = 2
#: Average difference between two images: nothing moved at all, or it is another picture.
SAME_PICTURE = 0.05
OTHER_PICTURE = 25.0
#: A face that suddenly is this much larger or smaller is a mistake.
MAX_GROWTH = 1.5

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


class FaceFinder:
    """Finds the faces in images that follow each other.

    Looking everywhere takes most of the work, so somebody who was there a moment ago is
    looked for in the same place first. New faces are looked for once a second, when
    somebody is gone, and when the picture suddenly changes.
    """

    def __init__(self, cancelled: Callable[[], bool] | None = None) -> None:
        try:
            self._landmarker = FaceLandmarker(
                models.ensure(models.FACE_LANDMARKER.id, cancelled=cancelled)
            )
        except JobCancelled as exc:
            raise ffmpeg.Cancelled("Cancelled.") from exc
        except Exception as exc:
            # No internet for the model, a damaged file, or a missing system library.
            raise FaceDetectionUnavailable(f"{type(exc).__name__}: {exc}") from exc
        self._sizes = list(SQUARES)
        self._known: list[np.ndarray] = []
        self._since_look = LOOK_EVERY

    def find(self, image: np.ndarray, *, change: float = 255.0) -> list[FaceObservation]:
        """Every face, in pixels of the image.

        ``change`` is the average difference with the image before it, from 0 to 255.
        """
        self._since_look += 1
        if change >= SAME_PICTURE:
            if change > OTHER_PICTURE or self._since_look >= LOOK_EVERY:
                self._look(image)
            elif self._known:
                followed = self._follow(image)
                if followed is None:
                    self._look(image)
                else:
                    self._known = followed
            elif self._since_look >= LOOK_EVERY_EMPTY:
                self._look(image)
        return [_to_observation(points) for points in self._known]

    def _follow(self, image: np.ndarray) -> list[np.ndarray] | None:
        """The same people as before, or None when it is not sure that they are."""
        followed: list[np.ndarray] = []
        for before in self._known:
            face = _face_at(before)
            points = self._landmarker.landmarks(image, face)
            if points is None:
                return None
            now = _face_at(points)
            if not 1 / MAX_GROWTH < now.width / max(face.width, 1.0) < MAX_GROWTH:
                return None
            if any(_is_same(now, _face_at(other)) for other in followed):
                return None
            followed.append(points)
        return followed

    def _look(self, image: np.ndarray) -> None:
        self._since_look = 0
        self._known = []
        for size in self._sizes:
            if found := _faces_in_squares(image, size, self._landmarker):
                self._known = found
                # The next image most likely needs the same size, so start there.
                self._sizes = [size, *(other for other in SQUARES if other != size)]
                return


def _face_at(points: np.ndarray) -> Face:
    """Where to look for the same face in the next image."""
    left, right = (points[eye].mean(axis=0) for eye in (_EYE_LANDMARKS[:2], _EYE_LANDMARKS[2:]))
    return Face(np.concatenate([points.min(axis=0), points.max(axis=0)]), np.array([left, right]))


def _faces_in_squares(
    frame: np.ndarray, size: float, landmarker: FaceLandmarker
) -> list[np.ndarray]:
    """Look in overlapping squares and return the landmarks of every face once, in pixels."""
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
    return list(islice((p for p in points if p is not None), MAX_FACES))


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
