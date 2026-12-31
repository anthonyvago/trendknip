"""Automatic framing: a crop path that follows the speaker.

Pipeline for one clip:

1. Look at the clip once (``looking.py``), and split it into shots, also where pictures
   fade over. Every shot gets its own framing, and nothing moves across a cut.
2. Link the faces into people per shot.
3. Per shot, choose whom to show and when to change (``speaker.py``). A slide without
   somebody in front of it is shown as a whole.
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
from .faces import DEFAULT_SAMPLE_FPS, FaceDetectionUnavailable, FaceObservation
from .looking import look
from .pictures import Picture, is_cut_off_slide
from .scenes import Shot
from .speaker import Subject, choose_subjects, talking_share
from .tracker import FaceTrack, build_tracks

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

#: A face that is seen for a smaller share of a long shot does not decide about all of it.
GLIMPSE = 0.25
LONG_SHOT_S = 3.0

#: Shorter than this, nobody can read a slide. And a face larger than this, as a share of
#: the shortest side, is somebody in front of a screen, not in a corner of it.
MIN_SLIDE_S = 1.0
SMALL_FACE = 0.1
#: The same for a wide shot of several people.
SMALL_IN_WIDE = 0.12
#: In a wide shot, somebody has to talk for this share of it to be shown alone.
CLEARLY_TALKS = 0.4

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

    seen = look(
        video,
        start_s=start_s,
        end_s=end_s,
        width=source_w,
        height=source_h,
        cancelled=cancelled,
    )
    speech = _speech(transcript, start_s, end_s) if transcript else None
    segments: list[CropSegment] = []
    faces: list[np.ndarray] = []
    for shot in seen.shots:
        tracks = _people(shot, _within(shot, seen.faces))
        if _is_slide(shot, tracks, _within(shot, seen.pictures), source_size, crop) or _is_unclear(
            shot, tracks, source_size
        ):
            segments.append(_whole(shot.start_s, shot.end_s, source_size))
            faces.append(_picture_heights(segments[-1], aspect))
            continue
        if all(_passes_by(track, shot) for track in tracks):
            # The rest of the shot is about something else.
            tracks = []
        room = (crop[0] * MAX_SPREAD, crop[1] * MAX_SPREAD)
        for subject in choose_subjects(shot, tracks, room=room, speech=speech):
            if subject.tracks or not segments or shot.duration_s > 1 / DEFAULT_SAMPLE_FPS:
                segments.append(_segment(subject, source_size, crop))
                _keep_still(segments)
                if segments[-1].fit:
                    faces.append(_picture_heights(segments[-1], aspect))
                elif subject.tracks:
                    faces.append(_face_heights(subject, segments[-1]))
            else:
                # Too short to have been looked at, such as a flash. Nobody will see it.
                segments.append(_hold(segments[-1], subject))

    if not any(segment.fit or segment.strategy is not Strategy.GENERAL for segment in segments):
        return centred

    log.info("Framed a clip of %d shot(s) in %d segment(s).", len(seen.shots), len(segments))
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


def _people(shot: Shot, seen: list[FaceObservation]) -> list[FaceTrack]:
    # In a short shot even one sighting has to do.
    images = shot.duration_s * DEFAULT_SAMPLE_FPS
    tracks = build_tracks(seen, min_sightings=3 if images >= 6 else 1)
    return [track for track in tracks if not track.is_photo] or tracks


def _is_glimpse(track: FaceTrack, shot: Shot) -> bool:
    return (
        shot.duration_s >= LONG_SHOT_S and track.end_s - track.start_s < GLIMPSE * shot.duration_s
    )


def _passes_by(track: FaceTrack, shot: Shot) -> bool:
    """Only there for a moment, and on the way to somewhere else.

    Whoever stays in one place was most likely there all the time, with the face turned away.
    """
    first, last = track.observations[0], track.observations[-1]
    return _is_glimpse(track, shot) and abs(last.cx - first.cx) > track.size


def _is_unclear(shot: Shot, tracks: list[FaceTrack], source: tuple[int, int]) -> bool:
    """A wide shot, such as of a stage, in which it is not clear who to show.

    Small faces are missed now and then, so who is seen most is not always who talks.
    """
    if not tracks or max(track.size for track in tracks) > SMALL_IN_WIDE * min(source):
        return False
    if all(_is_glimpse(track, shot) or track.is_photo for track in tracks):
        return True
    if len(tracks) == 1:
        return False
    talks = sorted((talking_share(track, shot) for track in tracks), reverse=True)
    return talks[0] < CLEARLY_TALKS or talks[1] > talks[0] / 2


def _within[T: (FaceObservation, Picture)](shot: Shot, seen: list[T]) -> list[T]:
    return [item for item in seen if shot.start_s <= item.t + ROUNDING_S < shot.end_s]


def _is_slide(
    shot: Shot,
    tracks: list[FaceTrack],
    pictures: list[Picture],
    source: tuple[int, int],
    crop: tuple[int, int],
) -> bool:
    """A slide or a screen that has to be shown as a whole.

    Also when the speaker is in a corner of it, but not when they are in front of it.
    """
    if shot.duration_s < MIN_SLIDE_S:
        return False
    sizes = [track.size for track in tracks if not track.is_photo]
    if sizes and max(sizes) > SMALL_FACE * min(source):
        return False
    left, top = (source[0] - crop[0]) / 2, (source[1] - crop[1]) / 2
    window = (
        left / source[0],
        top / source[1],
        (left + crop[0]) / source[0],
        (top + crop[1]) / source[1],
    )
    return is_cut_off_slide(pictures, window)


def _whole(start_s: float, end_s: float, source: tuple[int, int]) -> CropSegment:
    still = [CropKeyframe(start_s, 0.0, 0.0)]
    return CropSegment(start_s, end_s, *source, still, strategy=Strategy.WIDE, fit=True)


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
            return _whole(subject.start_s, subject.end_s, source)

    eyes = np.mean([track.edges(times, "eye_y", "eye_y")[0] for track in subject.tracks], axis=0)
    xs = _path((left + right - crop[0]) / 2, left, right, crop[0], source[0])
    ys = _path(eyes - EYE_LINE_RATIO * crop[1], top, bottom, crop[1], source[1])
    segment.keyframes = decimate(
        [CropKeyframe(float(t), float(x), float(y)) for t, x, y in zip(times, xs, ys, strict=True)]
    )
    return segment


def _picture_heights(segment: CropSegment, aspect: tuple[int, int]) -> np.ndarray:
    """The same for the whole picture, which is as wide as the frame and in the middle of it.

    Its own captions, slides, and people are everywhere in it, so all of it stays free.
    """
    count = len(np.arange(segment.start_s, segment.end_s, FACE_STEP_S))
    height = min(1.0, segment.height * aspect[0] / aspect[1] / segment.width)
    return np.tile([[(1 - height) / 2], [(1 + height) / 2]], count)


def _face_heights(subject: Subject, segment: CropSegment) -> np.ndarray:
    """Top and bottom of the faces at regular times, as fractions of the exported frame."""
    times = np.arange(subject.start_s, subject.end_s, FACE_STEP_S)
    top, bottom = _outline(subject, times, "top", "bottom")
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
