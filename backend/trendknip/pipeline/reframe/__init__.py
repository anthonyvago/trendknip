"""Automatic framing: a crop path that follows the speaker.

Pipeline for one clip:

1. Split into shots. Every cut gets its own framing, and nothing moves across it.
2. Sample face landmarks across the clip, and link them into people per shot.
3. Per shot, choose whom to show and when to change (``speaker.py``).
4. Find the calmest movement that keeps that person in the picture (``camera.py``).

The quality bar is "never jarring": no visible jitter, no cut-off faces, the
speaker on screen for essentially all of their speaking time. Every default here
is biased toward stillness — a locked frame that is slightly off-centre beats a
frame that is always correct and always moving. ``tests/framing_scenes.py`` measures it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np

from ..transcript import Transcript
from . import camera
from .croppath import (
    CropKeyframe,
    CropPath,
    CropSegment,
    Strategy,
    centre_crop,
    decimate,
    target_crop_size,
)
from .faces import DEFAULT_SAMPLE_FPS, FaceDetectionUnavailable, FaceObservation, sample_faces
from .scenes import Shot, detect_shots
from .speaker import Subject, choose_subjects
from .tracker import build_tracks

log = logging.getLogger(__name__)

__all__ = [
    "CropPath",
    "CropSegment",
    "FaceDetectionUnavailable",
    "Strategy",
    "build_crop_path",
]

#: Where the eye line sits within the crop, as a fraction of crop height.
#: Portrait convention puts the eyes near the upper third; 0.38 reads as
#: composed without leaving the chin tight to the bottom edge.
EYE_LINE_RATIO = 0.38

#: If faces together span more than this fraction of the crop, no crop can hold them
#: and the whole frame is shown (over a blurred background).
MAX_SPREAD = 0.9

#: A crop that keeps this much of the source leaves nothing to choose.
ALREADY_FITS = 0.98

#: Below this the picture stands still: moving would look like a mistake.
MIN_MOVING_S = 0.8

#: A change of framing smaller than this part of the picture is left out.
SMALL_JUMP = 0.05

#: How often to note the height of the faces.
FACE_STEP_S = 0.2

#: Images and cuts have times that are rounded differently.
ROUNDING_S = 0.001


def build_crop_path(
    video: Path,
    *,
    start_s: float,
    end_s: float,
    source_size: tuple[int, int],
    aspect: tuple[int, int],
    transcript: Transcript | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> CropPath:
    """Compute the crop path for one clip. Without faces it is a centred crop.

    Raises :class:`FaceDetectionUnavailable` when faces cannot be looked for.

    Preconditions:
        video exists; 0 <= start_s < end_s <= source duration.
    """
    duration = end_s - start_s
    source_w, source_h = source_size
    crop = target_crop_size(source_w, source_h, *aspect)
    centred = centre_crop(source_w, source_h, duration, aspect_w=aspect[0], aspect_h=aspect[1])

    if crop[0] * crop[1] > ALREADY_FITS * source_w * source_h:
        return centred

    observations = sample_faces(
        video,
        start_s=start_s,
        end_s=end_s,
        width=source_w,
        height=source_h,
        cancelled=cancelled,
    )
    if not observations:
        return centred

    shots = detect_shots(video, start_s=start_s, end_s=end_s, cancelled=cancelled)
    speech = _speech(transcript, start_s, end_s) if transcript else None
    segments: list[CropSegment] = []
    faces: list[np.ndarray] = []
    for shot in shots:
        seen = [o for o in observations if shot.start_s <= o.t + ROUNDING_S < shot.end_s]
        subjects = _subjects(shot, seen, crop, speech)
        for subject in subjects:
            if subject.tracks or not segments or shot.duration_s > 1 / DEFAULT_SAMPLE_FPS:
                segments.append(_segment(subject, source_size, crop))
                _keep_still(segments)
                if subject.tracks:
                    faces.append(_face_heights(subject, segments[-1], source_size, aspect))
            else:
                # Too short to have been looked at, such as a flash. Nobody will see it.
                segments.append(_hold(segments[-1], subject))

    log.info("Framed a clip of %d shot(s) in %d segment(s).", len(shots), len(segments))
    return CropPath(
        source_width=source_w, source_height=source_h, segments=segments, faces=_usual(faces)
    )


def _speech(transcript: Transcript, start_s: float, end_s: float) -> list[tuple[float, float]]:
    """When something is said, in seconds since the start of the clip."""
    return [
        (word.start - start_s, word.end - start_s)
        for word in transcript.words
        if word.end > start_s and word.start < end_s
    ]


def _subjects(
    shot: Shot,
    seen: list[FaceObservation],
    crop: tuple[int, int],
    speech: list[tuple[float, float]] | None,
) -> list[Subject]:
    # In a short shot even one sighting has to do.
    images = shot.duration_s * DEFAULT_SAMPLE_FPS
    tracks = build_tracks(seen, min_sightings=3 if images >= 6 else 1)
    room = (crop[0] * MAX_SPREAD, crop[1] * MAX_SPREAD)
    return choose_subjects(shot, tracks, room=room, speech=speech)


def _hold(previous: CropSegment, subject: Subject) -> CropSegment:
    last = previous.keyframes[-1]
    return replace(
        previous,
        start_s=subject.start_s,
        end_s=subject.end_s,
        keyframes=[replace(last, t=subject.start_s)],
    )


def _keep_still(segments: list[CropSegment]) -> None:
    """Undo a change of framing that is so small that it looks like a mistake.

    Mostly after a flash, which looks like a cut while the same person sits there.
    """
    if len(segments) < 2:
        return
    previous, segment = segments[-2:]
    old, new = previous.keyframes[-1], segment.keyframes[0]
    if (
        segment.is_static
        and segment.fit == previous.fit
        and abs(new.x - old.x) < SMALL_JUMP * segment.width
        and abs(new.y - old.y) < SMALL_JUMP * segment.height
    ):
        segment.keyframes = [replace(old, t=segment.start_s)]


def _segment(subject: Subject, source: tuple[int, int], crop: tuple[int, int]) -> CropSegment:
    """Frame one person or a group, moving along if needed."""
    centre = CropKeyframe(subject.start_s, (source[0] - crop[0]) / 2, (source[1] - crop[1]) / 2)
    segment = CropSegment(subject.start_s, subject.end_s, *crop, [centre])
    if not subject.tracks:
        return segment

    count = max(2, round((subject.end_s - subject.start_s) / camera.STEP_S) + 1)
    times = np.linspace(subject.start_s, subject.end_s, count)
    left, right = _outline(subject, times, "left", "right")
    top, bottom = _outline(subject, times, "top", "bottom")
    segment.strategy = Strategy.TRACK if len(subject.tracks) == 1 else Strategy.WIDE

    if segment.strategy is Strategy.WIDE:
        too_wide = (right - left > crop[0] * MAX_SPREAD) | (bottom - top > crop[1] * MAX_SPREAD)
        if too_wide.mean() > 0.1:
            segment.width, segment.height = source
            segment.keyframes = [CropKeyframe(subject.start_s, 0.0, 0.0)]
            segment.fit = True
            return segment

    eyes = np.mean([track.edges(times, "eye_y", "eye_y")[0] for track in subject.tracks], axis=0)
    xs = _path((left + right - crop[0]) / 2, left, right, crop[0], source[0])
    ys = _path(eyes - EYE_LINE_RATIO * crop[1], top, bottom, crop[1], source[1])
    segment.keyframes = decimate(
        [CropKeyframe(float(t), float(x), float(y)) for t, x, y in zip(times, xs, ys, strict=True)]
    )
    return segment


def _face_heights(
    subject: Subject, segment: CropSegment, source: tuple[int, int], aspect: tuple[int, int]
) -> np.ndarray:
    """Top and bottom of the faces at regular times, as fractions of the exported frame."""
    times = np.arange(subject.start_s, subject.end_s, FACE_STEP_S)
    top, bottom = _outline(subject, times, "top", "bottom")
    if segment.fit:
        # The whole picture as wide as the frame, in the middle of it.
        shown = source[0] * aspect[1] / aspect[0]
        above = (shown - source[1]) / 2
        return np.stack([top + above, bottom + above]) / shown
    window = np.interp(times, [k.t for k in segment.keyframes], [k.y for k in segment.keyframes])
    return np.stack([top - window, bottom - window]) / segment.height


def _usual(faces: list[np.ndarray]) -> tuple[float, float] | None:
    """Where they are for most of the clip: someone who bends over once does not count."""
    if not any(heights.size for heights in faces):
        return None
    tops, bottoms = np.concatenate(faces, axis=1).clip(0, 1)
    return (
        round(float(np.percentile(tops, 10)), 3),
        round(float(np.percentile(bottoms, 90)), 3),
    )


def _outline(
    subject: Subject, times: np.ndarray, first: str, last: str
) -> tuple[np.ndarray, np.ndarray]:
    """The edges around everyone in the group."""
    edges = [track.edges(times, first, last) for track in subject.tracks]
    return np.min([low for low, _ in edges], axis=0), np.max([high for _, high in edges], axis=0)


def _path(
    ideal: np.ndarray, near: np.ndarray, far: np.ndarray, extent: int, length: int
) -> np.ndarray:
    room = length - extent
    if room <= 0:
        return np.zeros(len(ideal))
    if len(ideal) <= MIN_MOVING_S / camera.STEP_S:
        ideal, near, far = (np.full(len(ideal), np.median(v)) for v in (ideal, near, far))
    return camera.follow(ideal, near, far, extent=extent, room=room)
