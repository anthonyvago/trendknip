"""Grouping face observations into per-person tracks.

Detection gives independent boxes per sampled frame with no identity. Linking
them into tracks is what lets the crop follow *a person* rather than whichever
box happened to be detected first that frame.

Matching uses IoU plus a centre-distance fallback: IoU alone breaks when someone
moves more than their own face width between samples, which at 5 fps is common.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from .faces import FaceObservation

#: Minimum IoU to link an observation to an existing track.
IOU_THRESHOLD = 0.25
#: Fallback: link if centres are within this multiple of the face width. Someone who runs
#: and is far away covers twice their face between two images.
CENTRE_DISTANCE_FACTOR = 2.4
#: As long as the faces are about equally large.
MAX_SIZE_RATIO = 1.5
#: A face that is lost for this long, for example in profile, is still the same person.
MAX_GAP_S = 2.0
#: And for this long behind a hand or a microphone, when they come back in the same place.
MAX_HIDDEN_S = 6.0
#: Even somebody who sits still moves more than this share of their face. And how much the
#: opening of the mouth of a photo seems to vary.
PHOTO_MOVES = 0.006
PHOTO_MOUTH = 1e-4
#: Sightings that make a person. Fewer are a mistake of the detector.
MIN_SIGHTINGS = 3


@dataclass
class FaceTrack:
    id: int
    observations: list[FaceObservation] = field(default_factory=list)

    @property
    def start_s(self) -> float:
        return self.observations[0].t

    @property
    def end_s(self) -> float:
        return self.observations[-1].t

    @cached_property
    def size(self) -> float:
        """Typical width of the face in pixels. Only for a finished track."""
        return statistics.median(o.width for o in self.observations)

    @cached_property
    def is_photo(self) -> bool:
        """A face in a picture on a slide: it stays exactly where it is, mouth included."""
        seen = self.observations
        if len(seen) < 5:
            return False
        moved = max(statistics.pstdev(o.cx for o in seen), statistics.pstdev(o.cy for o in seen))
        return (
            moved < PHOTO_MOVES * self.size
            and statistics.pvariance(o.mar for o in seen) < PHOTO_MOUTH
        )

    def is_visible(self, t: float) -> bool:
        """Whether this person is in view, also while the detector loses them briefly."""
        return self.start_s - 0.1 <= t <= self.end_s + 0.1

    def box_at(self, t: float) -> FaceObservation:
        return min(self.observations, key=lambda o: abs(o.t - t))

    def mouth_activity(self, start_s: float, end_s: float) -> float:
        """Variance of the mouth-aspect ratio over a window.

        A talking mouth opens and closes; a listening one holds roughly still.
        Variance captures that without needing to model phonemes, and is
        comparable between faces because the ratio is width-normalised.
        """
        window = [o.mar for o in self.observations if start_s <= o.t <= end_s]
        return statistics.pvariance(window) if len(window) >= 3 else 0.0

    def edges(self, times: np.ndarray, first: str, last: str) -> tuple[np.ndarray, np.ndarray]:
        """Two edges of the face at the given times, with moments that were missed filled in."""
        seen = [o.t for o in self.observations]
        return (
            np.interp(
                times, seen, _without_glitches([getattr(o, first) for o in self.observations])
            ),
            np.interp(
                times, seen, _without_glitches([getattr(o, last) for o in self.observations])
            ),
        )


def _without_glitches(values: list[float]) -> list[float]:
    """The middle of each three neighbours, so one bad measurement moves nothing."""
    middle = [statistics.median(values[i - 1 : i + 2]) for i in range(1, len(values) - 1)]
    return [values[0], *middle, *values[-1:]] if middle else values


def build_tracks(
    observations: list[FaceObservation], *, min_sightings: int = MIN_SIGHTINGS
) -> list[FaceTrack]:
    """Link the observations of one shot into tracks, the largest face first."""
    by_time: dict[float, list[FaceObservation]] = {}
    for observation in observations:
        by_time.setdefault(observation.t, []).append(observation)

    tracks: list[FaceTrack] = []
    for timestamp in sorted(by_time):
        seen = by_time[timestamp]
        # Greedy best-first matching: strongest pairing claimed first, so a
        # weak-but-valid match can't steal a track from a better candidate.
        pairs = [
            (score, track, observation)
            for track in tracks
            for observation in seen
            if (score := _match_score(track.observations[-1], observation)) > 0
        ]
        pairs.sort(key=lambda pair: pair[0], reverse=True)

        claimed_tracks: set[int] = set()
        claimed: set[int] = set()
        for _, track, observation in pairs:
            if track.id not in claimed_tracks and id(observation) not in claimed:
                track.observations.append(observation)
                claimed_tracks.add(track.id)
                claimed.add(id(observation))
        for observation in seen:
            if id(observation) not in claimed:
                tracks.append(FaceTrack(len(tracks), [observation]))

    people = [track for track in tracks if len(track.observations) >= min_sightings]
    return sorted(people, key=lambda track: track.size, reverse=True)


def _match_score(last: FaceObservation, observation: FaceObservation) -> float:
    """Score linking ``observation`` to a track that ends with ``last``; 0 means no link."""
    gap = observation.t - last.t
    iou = last.iou(observation)
    if gap > MAX_GAP_S and (gap > MAX_HIDDEN_S or iou < IOU_THRESHOLD):
        return 0.0
    if iou >= IOU_THRESHOLD:
        return 1.0 + iou

    # At 5 fps a person can move further than their own face width between
    # samples, which zeroes IoU on a perfectly good match. Fall back to
    # proximity scaled by face size. After a gap they can have moved further still.
    if not 1 / MAX_SIZE_RATIO < observation.width / last.width < MAX_SIZE_RATIO:
        return 0.0
    elapsed = 1 + gap / 2
    distance = ((last.cx - observation.cx) ** 2 + (last.cy - observation.cy) ** 2) ** 0.5
    tolerance = max(last.width, observation.width) * CENTRE_DISTANCE_FACTOR * elapsed
    return max(0.0, 1.0 - distance / tolerance)
