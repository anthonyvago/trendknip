"""Face observation via MediaPipe's FaceLandmarker.

Landmarks rather than plain detection boxes, for two reasons: eye positions give
the headroom rule something real to anchor to, and lip landmarks give a
mouth-aspect ratio whose variance over time is the cheapest usable
active-speaker signal.

MediaPipe 1.0 removed the legacy ``mp.solutions`` API, so this uses the Tasks
API with a downloaded model bundle.
"""

from __future__ import annotations

import contextlib
import logging
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from ... import models
from ...errors import JobCancelled
from .. import ffmpeg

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

#: Maximum simultaneous faces. Beyond four, framing decisions stop being
#: meaningful and we fall back to a wide shot regardless.
MAX_FACES = 4

# Canonical FaceMesh landmark indices.
_UPPER_INNER_LIP = 13
_LOWER_INNER_LIP = 14
_LEFT_MOUTH_CORNER = 61
_RIGHT_MOUTH_CORNER = 291
_EYE_LANDMARKS = (33, 133, 362, 263)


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

    def moved(self, x: float, y: float) -> FaceObservation:
        return replace(self, cx=self.cx + x, cy=self.cy + y, eye_y=self.eye_y + y)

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
    max_faces: int = MAX_FACES,
    cancelled: Callable[[], bool] | None = None,
) -> list[FaceObservation]:
    """Sample the video and return every face observed, in clip-relative time.

    ``width`` and ``height`` are those of the displayed video; positions are in that space.
    """
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import (
            FaceLandmarker,
            FaceLandmarkerOptions,
            RunningMode,
        )

        model_file = models.ensure(models.FACE_LANDMARKER.id, cancelled=cancelled)
    except JobCancelled as exc:
        raise ffmpeg.Cancelled("Cancelled.") from exc
    except (ImportError, OSError, models.ModelDownloadError) as exc:
        raise FaceDetectionUnavailable(str(exc)) from exc

    options = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_file)),
        running_mode=RunningMode.IMAGE,
        num_faces=max_faces,
        min_face_detection_confidence=0.4,
    )

    try:
        # MediaPipe loads its native library only here, not at the import above.
        detector = FaceLandmarker.create_from_options(options)
    except (OSError, RuntimeError, ValueError) as exc:
        raise FaceDetectionUnavailable(str(exc)) from exc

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
    with detector as landmarker, contextlib.closing(frames):

        def detect(image: np.ndarray) -> list[Any]:
            data = mp.Image(image_format=mp.ImageFormat.SRGB, data=image)
            return landmarker.detect(data).face_landmarks or []

        for timestamp, frame in frames:
            if cancelled is not None and cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            for size in sizes:
                if found := _faces_in_squares(frame, size, detect):
                    observations += [face.placed(timestamp, 1 / shrink) for face in found]
                    # The next frame most likely needs the same size, so start there.
                    sizes = [size, *(other for other in SQUARES if other != size)]
                    break

    log.info("Sampled %d face observations.", len(observations))
    return observations


def _faces_in_squares(
    frame: np.ndarray, size: float, detect: Callable[[np.ndarray], list[Any]]
) -> list[FaceObservation]:
    """Look in overlapping squares and return every face once, in pixels of the frame."""
    height, width = frame.shape[:2]
    side = round(min(width, height) * size)
    found: list[tuple[float, FaceObservation]] = []
    for top in _offsets(height, side):
        for left in _offsets(width, side):
            square = np.ascontiguousarray(frame[top : top + side, left : left + side])
            for landmarks in detect(square):
                face = _to_observation(landmarks, side)
                if face is not None:
                    room = min(face.left, face.top, side - face.right, side - face.bottom)
                    found.append((room, face.moved(left, top)))

    # A face in two squares: keep the one furthest from an edge, which sees all of it.
    unique: list[FaceObservation] = []
    for _, face in sorted(found, key=lambda item: item[0], reverse=True):
        if all(
            math.hypot(face.cx - other.cx, face.cy - other.cy) > max(face.width, other.width) / 2
            for other in unique
        ):
            unique.append(face)
    return unique


def _offsets(length: int, side: int) -> list[int]:
    """Where squares start so that neighbours overlap by at least half."""
    steps = math.ceil((length - side) / (side / 2))
    return [round(i * (length - side) / steps) for i in range(steps + 1)] if steps else [0]


def _to_observation(landmarks: Sequence[Any], side: int) -> FaceObservation | None:
    """Convert landmarks, as fractions of a square, to an observation in its pixels."""
    if not landmarks:
        return None

    xs = [lm.x * side for lm in landmarks]
    ys = [lm.y * side for lm in landmarks]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if max_x - min_x <= 1 or max_y - min_y <= 1:
        return None

    return FaceObservation(
        t=0.0,
        cx=(min_x + max_x) / 2,
        cy=(min_y + max_y) / 2,
        width=max_x - min_x,
        height=max_y - min_y,
        eye_y=sum(ys[i] for i in _EYE_LANDMARKS) / len(_EYE_LANDMARKS),
        mar=_mouth_aspect_ratio(xs, ys),
    )


def _mouth_aspect_ratio(xs: list[float], ys: list[float]) -> float:
    """Mouth opening height divided by mouth width.

    Normalising by mouth width makes the value comparable between a face close
    to camera and one further away, which matters when comparing two people in
    the same frame.
    """
    try:
        opening = abs(ys[_LOWER_INNER_LIP] - ys[_UPPER_INNER_LIP])
        mouth_width = abs(xs[_RIGHT_MOUTH_CORNER] - xs[_LEFT_MOUTH_CORNER])
    except IndexError:
        return 0.0
    return opening / mouth_width if mouth_width > 1 else 0.0
