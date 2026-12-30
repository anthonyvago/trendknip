"""Who to show, and when to change.

The signal is mouth movement: how much the opening of a mouth varies over a few seconds.
It confuses talking with laughing and chewing, so it only counts while something is said,
and it is weighed against how long and how large someone is in view.

The choice is made for a whole shot at once. Every moment gives points for each person,
and for showing everyone together. The best sequence wins, where every change costs
points. That way a stranger who walks through the picture does not take over, two people
who take turns are shown in turn, and nobody has to be recognised.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .scenes import Shot
from .tracker import FaceTrack

#: Seconds between two moments at which a choice is made.
STEP_S = 0.2

#: Mouth movement is measured this far before and after a moment.
WINDOW_S = 0.8

#: Variance of the mouth opening below which a mouth is closed or still.
STILL_MOUTH = 0.0004

#: Someone speaks from this share of all mouth movement in view, and certainly from the
#: second. In between it is not clear who does.
UNCLEAR_SHARE, CLEAR_SHARE = 0.6, 0.8

#: Points per second.
IN_VIEW = 0.5
SPEAKING = 1.0
TOGETHER = 1.6  # everyone fits in the picture, so there is nothing to choose
WHOLE_PICTURE = 0.95  # everyone is visible, but small
#: The person shown is not there while someone else is. Never worth it.
EMPTY = -3.0

#: Points that a change costs, so one needs about a second of clear advantage.
CHANGE = 1.0

#: Nothing is shown shorter than this, unless the shot itself is.
MIN_HOLD_S = 1.5

#: A face smaller than this share of the largest face is background.
BACKGROUND = 0.4


@dataclass
class Subject:
    """What to show for a while: one person, everyone when it is not clear who, or nobody."""

    start_s: float
    end_s: float
    tracks: list[FaceTrack]


def choose_subjects(
    shot: Shot,
    tracks: Sequence[FaceTrack],
    *,
    room: tuple[float, float],
    speech: Sequence[tuple[float, float]] | None = None,
) -> list[Subject]:
    """Divide a shot over the people in it.

    ``room`` is the width and height that faces may take up together to be shown at once.
    ``speech`` holds the times at which something is said, or None when that is unknown.
    """
    if len(tracks) <= 1:
        return [Subject(shot.start_s, shot.end_s, list(tracks))]

    times = np.arange(shot.start_s, shot.end_s, STEP_S)
    points = _points(times, tracks, room, speech) * STEP_S
    chosen = _best_sequence(points)
    _drop_short(chosen, points)

    edges = [0, *(np.flatnonzero(np.diff(chosen)) + 1), len(times)]
    subjects = []
    for first, last in zip(edges, edges[1:], strict=False):
        start = float(times[first])
        end = shot.end_s if last == len(times) else float(times[last])
        if chosen[first] < len(tracks):
            shown = [tracks[chosen[first]]]
        else:
            main = _main(tracks)
            shown = [track for track in main if track.start_s < end and track.end_s >= start]
        subjects.append(Subject(start, end, shown))
    return subjects


def _main(tracks: Sequence[FaceTrack]) -> list[FaceTrack]:
    largest = max(track.size for track in tracks)
    return [track for track in tracks if track.size >= BACKGROUND * largest]


def _points(
    times: np.ndarray,
    tracks: Sequence[FaceTrack],
    room: tuple[float, float],
    speech: Sequence[tuple[float, float]] | None,
) -> np.ndarray:
    """Points per second for every track, and in the last column for everyone together."""
    visible = np.array([[track.is_visible(t) for track in tracks] for t in times])
    size = np.array([track.size for track in tracks])
    main = np.isin([track.id for track in tracks], [track.id for track in _main(tracks)])

    activity = np.array(
        [[track.mouth_activity(t - WINDOW_S, t + WINDOW_S) for track in tracks] for t in times]
    )
    activity = np.where(visible & (activity >= STILL_MOUTH), activity, 0.0)
    if speech is not None:
        said = [any(start - 0.3 <= t <= end + 0.3 for start, end in speech) for t in times]
        activity[~np.array(said)] = 0.0
    share = activity / np.maximum(activity.sum(axis=1, keepdims=True), 1e-9)
    speaking = np.clip((share - UNCLEAR_SHARE) / (CLEAR_SHARE - UNCLEAR_SHARE), 0, 1)

    points = visible * (IN_VIEW * size / size.max() + SPEAKING * speaking)
    someone = (visible & main).any(axis=1, keepdims=True)
    points = np.where(someone & ~visible, EMPTY, points)

    together = np.zeros(len(times))
    for index, t in enumerate(times):
        present = [
            track.box_at(t)
            for track, here in zip(tracks, visible[index] & main, strict=True)
            if here
        ]
        if len(present) >= 2:
            width = max(b.right for b in present) - min(b.left for b in present)
            height = max(b.bottom for b in present) - min(b.top for b in present)
            fits = width <= room[0] and height <= room[1]
            together[index] = TOGETHER if fits else WHOLE_PICTURE
    return np.column_stack([points, together])


def _best_sequence(points: np.ndarray) -> np.ndarray:
    """The column to choose at every moment for the highest total, changes included."""
    total = points[0].copy()
    came_from = np.zeros(points.shape, dtype=int)
    for index in range(1, len(points)):
        best = int(total.argmax())
        changes = total[best] - CHANGE > total
        came_from[index] = np.where(changes, best, np.arange(len(total)))
        total = np.where(changes, total[best] - CHANGE, total) + points[index]

    chosen = np.empty(len(points), dtype=int)
    chosen[-1] = total.argmax()
    for index in range(len(points) - 1, 0, -1):
        chosen[index - 1] = came_from[index, chosen[index]]
    return chosen


def _drop_short(chosen: np.ndarray, points: np.ndarray) -> None:
    """Give a stretch that is too short to its best neighbour, unless that shows nobody."""
    least = round(MIN_HOLD_S / STEP_S)
    kept: set[int] = set()
    while True:
        edges = [0, *(np.flatnonzero(np.diff(chosen)) + 1), len(chosen)]
        short = [
            (last - first, first, last)
            for first, last in zip(edges, edges[1:], strict=False)
            if last - first < least and first not in kept
        ]
        if not short or len(edges) == 2:
            return
        _, first, last = min(short)
        neighbours = [chosen[i] for i in (first - 1, last) if 0 <= i < len(chosen)]
        best = max(neighbours, key=lambda column: points[first:last, column].sum())
        if points[first:last, best].min() < 0:
            kept.add(first)
        else:
            chosen[first:last] = best
