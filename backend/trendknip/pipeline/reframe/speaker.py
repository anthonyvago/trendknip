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

from .faces import FaceObservation
from .scenes import Shot
from .tracker import FaceTrack

#: Seconds between two moments at which a choice is made.
STEP_S = 0.2

#: Mouth movement is measured this far before and after a moment.
WINDOW_S = 0.8

#: Variance of the mouth opening below which a mouth is closed or still.
STILL_MOUTH = 0.0004
#: Talking measures about 0.01. Above this the landmarks jump about, on a face that is
#: turned away or bent down, and say nothing about the mouth.
WILD_MOUTH = 0.06

#: Someone speaks from this share of all mouth movement in view, and certainly from the
#: second. In between it is not clear who does.
UNCLEAR_SHARE, CLEAR_SHARE = 0.6, 0.8

#: Points per second.
IN_VIEW = 0.5
SPEAKING = 1.0
TOGETHER = 1.6  # the people who talk fit in the picture, so there is nothing to choose
WHOLE_PICTURE = 0.95  # everyone is visible, but small
#: The person shown is not there while someone else is. Never worth it.
EMPTY = -3.0

#: Points that a change costs, so one needs about a second of clear advantage.
CHANGE = 1.0

#: Nothing is shown shorter than this, unless the shot itself is.
MIN_HOLD_S = 1.5

#: Extra points to go to the whole picture, small: that is the largest change there is.
CHANGE_TO_WHOLE = 1.0

#: A face smaller than this share of the largest face is background.
BACKGROUND = 0.4
#: So is somebody who is only there for a moment: at least this share of the shot, or this
#: long, makes a person who can be part of a conversation.
PART_OF_SHOT = 0.25
LONG_ENOUGH_S = 4.0

#: Mouths also seem to move when a head does. Somebody who hardly talks in the whole shot,
#: compared with who talks most, counts for less.
HARDLY_TALKS = 0.29
DOUBT = 0.3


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
    points = _points(times, tracks, room, speech, shot.duration_s) * STEP_S
    everyone = _main(tracks, shot.duration_s)
    fits = np.array([_fit_together(_present(everyone, t), room) for t in times])
    chosen = _best_sequence(points, change_to_last=CHANGE + CHANGE_TO_WHOLE * (~fits))
    _drop_short(chosen, points)

    edges = [0, *(np.flatnonzero(np.diff(chosen)) + 1), len(times)]
    subjects = []
    for first, last in zip(edges, edges[1:], strict=False):
        start = float(times[first])
        end = shot.end_s if last == len(times) else float(times[last])
        if chosen[first] < len(tracks):
            shown = [tracks[chosen[first]]]
        else:
            shown = [track for track in everyone if track.start_s < end and track.end_s >= start]
        subjects.append(Subject(start, end, shown))
    return subjects


def talking_share(track: FaceTrack, shot: Shot) -> float:
    """For how much of the shot the mouth of this person moves."""
    times = np.arange(shot.start_s, shot.end_s, STEP_S)
    return float(
        np.mean(
            [
                track.is_visible(t)
                and STILL_MOUTH <= track.mouth_activity(t - WINDOW_S, t + WINDOW_S) <= WILD_MOUTH
                for t in times
            ]
        )
    )


def _main(tracks: Sequence[FaceTrack], shot_s: float) -> list[FaceTrack]:
    """The people the shot is about."""
    stay = [
        track
        for track in tracks
        if track.end_s - track.start_s >= min(PART_OF_SHOT * shot_s, LONG_ENOUGH_S)
    ] or list(tracks)
    largest = max(track.size for track in stay)
    return [track for track in stay if track.size >= BACKGROUND * largest]


def _present(tracks: Sequence[FaceTrack], t: float) -> list[FaceObservation]:
    return [track.box_at(t) for track in tracks if track.is_visible(t)]


def _fit_together(boxes: Sequence[FaceObservation], room: tuple[float, float]) -> bool:
    if not boxes:
        return True
    width = max(b.right for b in boxes) - min(b.left for b in boxes)
    height = max(b.bottom for b in boxes) - min(b.top for b in boxes)
    return width <= room[0] and height <= room[1]


def _points(
    times: np.ndarray,
    tracks: Sequence[FaceTrack],
    room: tuple[float, float],
    speech: Sequence[tuple[float, float]] | None,
    shot_s: float,
) -> np.ndarray:
    """Points per second for every track, and in the last column for everyone together."""
    visible = np.array([[track.is_visible(t) for track in tracks] for t in times])
    size = np.array([track.size for track in tracks])
    everyone = _main(tracks, shot_s)
    main = np.isin([track.id for track in tracks], [track.id for track in everyone])

    activity = np.array(
        [[track.mouth_activity(t - WINDOW_S, t + WINDOW_S) for track in tracks] for t in times]
    )
    moves = (activity >= STILL_MOUTH) & (activity <= WILD_MOUTH)
    activity = np.where(visible & moves, activity, 0.0)
    if speech is not None:
        said = [any(start - 0.3 <= t <= end + 0.3 for start, end in speech) for t in times]
        activity[~np.array(said)] = 0.0
    share = _share(activity)
    talked = share.sum(axis=0)
    hardly = talked < HARDLY_TALKS * talked.max()
    share = _share(np.where(hardly, DOUBT * activity, activity))
    speaking = np.clip((share - UNCLEAR_SHARE) / (CLEAR_SHARE - UNCLEAR_SHARE), 0, 1)
    speaking = np.where(hardly, DOUBT * speaking, speaking)

    points = visible * (IN_VIEW * np.minimum(1, size / size[main].max()) + SPEAKING * speaking)
    someone = (visible & main).any(axis=1, keepdims=True)
    points = np.where(someone & ~visible, EMPTY, points)

    silent = {track.id for track, is_hardly in zip(tracks, hardly, strict=True) if is_hardly}
    together = np.zeros(len(times))
    for index, t in enumerate(times):
        present = _present(everyone, t)
        if len(present) >= 2:
            in_talk = sum(track.is_visible(t) and track.id not in silent for track in everyone)
            fit = in_talk >= 2 and _fit_together(present, room)
            together[index] = TOGETHER if fit else WHOLE_PICTURE
    return np.column_stack([points, together])


def _share(activity: np.ndarray) -> np.ndarray:
    return activity / np.maximum(activity.sum(axis=1, keepdims=True), 1e-9)


def _best_sequence(points: np.ndarray, change_to_last: np.ndarray) -> np.ndarray:
    """The column to choose at every moment for the highest total, changes included.

    ``change_to_last`` is what it costs at every moment to change to the last column.
    """
    total = points[0].copy()
    came_from = np.zeros(points.shape, dtype=int)
    for index in range(1, len(points)):
        best = int(total.argmax())
        cost = np.full(len(total), CHANGE)
        cost[-1] = change_to_last[index]
        changes = total[best] - cost > total
        came_from[index] = np.where(changes, best, np.arange(len(total)))
        total = np.where(changes, total[best] - cost, total) + points[index]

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
