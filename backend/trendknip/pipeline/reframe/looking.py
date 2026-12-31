"""Look at a clip once, for everything the framing needs to know: cuts, faces, and slides.

FFmpeg decodes the video one time and gives two versions of it: images for the faces, five
times per second, and a small version of every frame, in which it looks for cuts.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import ffmpeg
from .faces import DEFAULT_SAMPLE_FPS, MAX_IMAGE_SIDE, FaceFinder, FaceObservation
from .pictures import Picture, Reader, soft_cuts
from .scenes import CUT_FILTER, Shot, cuts_in, split_at_cuts

log = logging.getLogger(__name__)


@dataclass
class Seen:
    """In seconds since the start of the clip, and in pixels of the video."""

    shots: list[Shot]
    faces: list[FaceObservation] = field(default_factory=list)
    pictures: list[Picture] = field(default_factory=list)


def look(
    video: Path,
    *,
    start_s: float,
    end_s: float,
    width: int,
    height: int,
    cancelled: Callable[[], bool] | None = None,
) -> Seen:
    """``width`` and ``height`` are those of the displayed video.

    Raises :class:`FaceDetectionUnavailable` when faces cannot be looked for.
    """
    finder = FaceFinder(cancelled)
    reader = Reader()
    shrink = min(1.0, MAX_IMAGE_SIDE / max(width, height))
    messages: list[str] = []
    frames = ffmpeg.read_frames(
        video,
        start_s=start_s,
        end_s=end_s,
        fps=DEFAULT_SAMPLE_FPS,
        width=max(2, round(width * shrink)),
        height=max(2, round(height * shrink)),
        also=CUT_FILTER,
        messages=messages.append,
    )
    faces: list[FaceObservation] = []
    pictures: list[Picture] = []
    with contextlib.closing(frames):
        for t, image in frames:
            if cancelled is not None and cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            pictures.append(reader.read(t, image))
            found = finder.find(image, change=pictures[-1].change)
            faces += [face.placed(t, 1 / shrink) for face in found]

    cuts = cuts_in("".join(messages))
    cuts = sorted([*cuts, *soft_cuts(pictures, cuts)])
    log.info("Saw %d faces and %d cuts in %d images.", len(faces), len(cuts), len(pictures))
    return Seen(split_at_cuts(cuts, end_s - start_s), faces, pictures)
