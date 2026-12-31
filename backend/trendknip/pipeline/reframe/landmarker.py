"""Find faces and their landmarks in an image, with Google's MediaPipe models.

Two networks from ``face_landmarker.task``. The first finds faces in a small copy of the
image. The second looks at each face up close, turned upright, and gives 478 points on it.
The steps around them follow MediaPipe's own, so the results are nearly the same. MediaPipe itself
is not used, because it reports to Google every time it runs, without a way to turn that off.
"""

from __future__ import annotations

import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from ...privacy import load_onnxruntime
from .tflite import to_onnx

#: Pixels of the square images that the networks take.
DETECTOR_SIZE = 128
LANDMARK_SIZE = 256

#: How sure the networks have to be that there is a face.
MIN_DETECTION = 0.4
MIN_PRESENCE = 0.5

#: Found faces that overlap more than this are the same one.
SAME_FACE = 0.3

#: The second network sees this much more than the face alone.
SURROUNDINGS = 1.5


def _anchors() -> np.ndarray:
    """The centres of the places where the first network looks: two grids over the image."""
    centres = []
    for cells, looks in ((16, 2), (8, 6)):
        ys, xs = np.mgrid[0:cells, 0:cells]
        grid = np.stack([xs.ravel(), ys.ravel()], axis=1)
        centres.append(np.repeat((grid + 0.5) / cells, looks, axis=0))
    return np.concatenate(centres).astype(np.float32)


ANCHORS = _anchors()


@dataclass
class Face:
    """Where a face is, in pixels: left, top, right, and bottom, and the middle of each eye."""

    box: np.ndarray
    eyes: np.ndarray

    @property
    def width(self) -> float:
        return float(self.box[2] - self.box[0])

    @property
    def centre(self) -> np.ndarray:
        return (self.box[:2] + self.box[2:]) / 2

    def moved(self, x: int, y: int) -> Face:
        return Face(self.box + (x, y, x, y), self.eyes + (x, y))


class FaceLandmarker:
    def __init__(self, model_file: Path) -> None:
        ort = load_onnxruntime()
        options = ort.SessionOptions()
        # The networks are so small that sharing the work costs more than it saves.
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        with zipfile.ZipFile(model_file) as bundle:
            self._detector, self._landmarks = (
                ort.InferenceSession(
                    to_onnx(bundle.read(f"{name}.tflite")),
                    options,
                    providers=["CPUExecutionProvider"],
                )
                for name in ("face_detector", "face_landmarks_detector")
            )

    def find(self, square: np.ndarray) -> list[Face]:
        """The faces in a square RGB image, the surest first."""
        side = len(square)
        whole = _cut(square, np.array([side / 2, side / 2]), side, 0.0, DETECTOR_SIZE)
        raw, scores = _run(self._detector, whole * 2 - 1)
        certainty = 1 / (1 + np.exp(-np.clip(scores.ravel(), -80, 80)))
        likely = np.flatnonzero(certainty >= MIN_DETECTION)
        likely = likely[np.argsort(-certainty[likely], kind="stable")]

        # Four numbers for the box, then six points on the face, of which two are the eyes.
        values = raw.reshape(-1, 16)[likely] / DETECTOR_SIZE
        centres = values[:, 0:2] + ANCHORS[likely]
        half = values[:, 2:4] / 2
        boxes = np.concatenate([centres - half, centres + half], axis=1) * side
        eyes = (values[:, 4:8] + np.tile(ANCHORS[likely], 2)) * side
        certainty = certainty[likely]

        faces = []
        left = np.arange(len(likely))
        while left.size:
            same = _overlap(boxes[left[0]], boxes[left]) > SAME_FACE
            same[0] = True
            group = left[same]
            weights = certainty[group] / certainty[group].sum()
            faces.append(Face(weights @ boxes[group], (weights @ eyes[group]).reshape(2, 2)))
            left = left[~same]
        return faces

    def landmarks(self, image: np.ndarray, face: Face) -> np.ndarray | None:
        """478 rows of x and y in pixels, or None when it is not a face after all."""
        size = float((face.box[2:] - face.box[:2]).max()) * SURROUNDINGS
        across, down = face.eyes[1] - face.eyes[0]
        angle = math.atan2(down, across)
        points, presence, _ = _run(
            self._landmarks, _cut(image, face.centre, size, angle, LANDMARK_SIZE)
        )
        if presence.item() < MIN_PRESENCE:
            return None
        inside = points.reshape(-1, 3)[:, :2] / LANDMARK_SIZE - 0.5
        return face.centre + size * inside @ _rotation(angle)


def _run(network: Any, pixels: np.ndarray) -> list[np.ndarray]:
    batch = pixels.transpose(2, 0, 1)[None]
    return network.run(None, {network.get_inputs()[0].name: batch})


def _rotation(angle: float) -> np.ndarray:
    """Turns rows of (x, y)."""
    return np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])


def _overlap(box: np.ndarray, others: np.ndarray) -> np.ndarray:
    """Shared area divided by the area together."""
    size = np.clip(np.minimum(box[2:], others[:, 2:]) - np.maximum(box[:2], others[:, :2]), 0, None)
    shared = size.prod(axis=1)
    areas = (others[:, 2:] - others[:, :2]).prod(axis=1)
    return shared / np.maximum((box[2:] - box[:2]).prod() + areas - shared, 1e-9)


def _cut(
    image: np.ndarray, centre: np.ndarray, size: float, angle: float, pixels: int
) -> np.ndarray:
    """A turned square out of an image, with values from 0 to 1.

    ``centre`` and ``size`` are pixels of the image. Outside it, the edge continues.
    """
    height, width = image.shape[:2]
    steps = (np.arange(pixels, dtype=np.float32) + 0.5) / pixels - 0.5
    turn = size * _rotation(angle)
    # Position in the image for every pixel of the result.
    xs, ys = (
        np.clip(
            centre[axis] + steps * turn[0, axis] + steps[:, None] * turn[1, axis] - 0.5,
            0,
            length - 1,
        )
        for axis, length in enumerate((width, height))
    )
    x0 = np.minimum(xs.astype(np.intp), width - 2)
    y0 = np.minimum(ys.astype(np.intp), height - 2)
    right, down = ((at - whole).astype(np.float32)[..., None] for at, whole in ((xs, x0), (ys, y0)))

    flat = image.reshape(-1, 3)
    start = y0 * width + x0
    corners = [flat[start + step].astype(np.float32) for step in (0, 1, width, width + 1)]
    upper = corners[0] + (corners[1] - corners[0]) * right
    lower = corners[2] + (corners[3] - corners[2]) * right
    return (upper + (lower - upper) * down) / 255
