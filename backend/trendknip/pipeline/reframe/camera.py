"""How the picture moves along with a face.

The whole clip is known in advance, so this does not react to a face like a camera
operator would, but looks for the best movement of all: the one with the lowest total
cost over a shot. Standing still costs nothing, starting to move costs a lot, and losing a
part of the face costs more than anything else. The picture therefore stays put while
someone sways or leans, leaves in time when someone walks away, and speeds up and slows
down gradually.

Everything is measured in the size of the crop, so 4K moves the same way as 720p.
"""

from __future__ import annotations

import numpy as np

#: Seconds between two positions.
STEP_S = 0.2

#: Positions that are considered, as a fraction of the crop. Also the unit of speed: one
#: grid step per time step.
GRID = 0.02

#: Within this distance from the ideal place there is no reason to move.
COMFORT = 0.1

#: Room to keep between a face and the edge of the picture.
MARGIN = 0.04

#: Grid steps per time step: 2.4 times the picture per second.
MAX_SPEED = 24
#: Change of speed per time step: at most 1.5 times the picture per second squared.
MAX_CHANGE = 3

OFF_CENTRE = 1.0  # per second, at twice the comfortable distance
START = 2.5
CHANGE = 0.03  # times the change of speed squared
MOVE = 0.01  # times the speed
LOST = 100.0  # a part of the face is not in the picture
#: Decides between places that are all comfortable.
NUDGE = 0.05


def follow(
    ideal: np.ndarray, near: np.ndarray, far: np.ndarray, *, extent: float, room: float
) -> np.ndarray:
    """Where the crop starts, for every time step of a shot.

    ``ideal`` is where the crop would best start. ``near`` and ``far`` are the edges of the
    face. ``extent`` is the size of the crop in this direction, and ``room`` how far it can
    move. All are pixels of the source.
    """
    ideal = np.clip(ideal, 0, room)
    low = np.clip(far + MARGIN * extent - extent, 0, room)
    high = np.clip(near - MARGIN * extent, 0, room)
    # A face larger than the picture cannot be inside it, only in the middle.
    too_large = low > high
    low[too_large] = high[too_large] = ideal[too_large]

    if low.max() <= high.min():
        # One place shows the face all the time. Is it also comfortable all the time?
        middle = (ideal.min() + ideal.max()) / 2
        if ideal.max() - middle <= COMFORT * extent:
            return np.full(len(ideal), np.clip(middle, low.max(), high.min()))

    count = max(2, round(room / (GRID * extent)) + 1)
    places = np.linspace(0, room, count)
    distance = np.abs(places - ideal[:, None]) / extent
    outside = np.maximum(low[:, None] - places, places - high[:, None]) / extent
    grid = 0.5 * places[1] / extent  # the nearest place may be just outside
    cost = STEP_S * (
        OFF_CENTRE * (np.maximum(distance - COMFORT, 0) / COMFORT) ** 2
        + NUDGE * distance
        + np.where(outside > grid, LOST * (1 + outside), 0)
    )
    path = _ease(places[_cheapest(cost)])
    # Easing may use the margin, but never lets go of the face itself.
    spare = MARGIN * extent
    return np.clip(np.clip(path, low - spare, high + spare), 0, room)


def _cheapest(cost: np.ndarray) -> np.ndarray:
    """The cheapest sequence of places, given the cost of every place at every moment."""
    steps, count = cost.shape
    speeds = np.arange(-MAX_SPEED, MAX_SPEED + 1)
    changes = range(-MAX_CHANGE, MAX_CHANGE + 1)
    move = MOVE * np.abs(speeds)
    # Arriving somewhere at some speed means coming from this place.
    origin = np.arange(count) - speeds[:, None]
    possible = (origin >= 0) & (origin < count)
    origin = np.clip(origin, 0, count - 1)

    total = cost[0] + (START * (speeds != 0) + move)[:, None]
    history = np.empty((steps, len(speeds), count), dtype=np.int8)
    for step in range(1, steps):
        options = np.full((len(changes), len(speeds), count), np.inf)
        for index, change in enumerate(changes):
            now = slice(max(0, change), len(speeds) + min(0, change))
            before = slice(max(0, -change), len(speeds) + min(0, -change))
            options[index, now] = total[before] + CHANGE * change**2
        # Leaving from standstill.
        still = MAX_SPEED
        for index, change in enumerate(changes):
            if change:
                options[index, still + change] += START
        best = options.argmin(axis=0)
        cheapest = np.take_along_axis(options, best[None], axis=0)[0]
        history[step] = np.take_along_axis(best, origin, axis=1)
        arrived = np.where(possible, np.take_along_axis(cheapest, origin, axis=1), np.inf)
        total = arrived + move[:, None] + cost[step]

    chosen = np.empty(steps, dtype=int)
    speed, place = divmod(int(total.argmin()), count)
    for step in range(steps - 1, -1, -1):
        chosen[step] = place
        if step:
            change = changes[history[step, speed, place]]
            place -= int(speeds[speed])
            speed -= int(change)
    return chosen


def _ease(places: np.ndarray) -> np.ndarray:
    """Round off the steps of the grid, looking equally far back and ahead."""
    kernel = np.array([1, 4, 6, 4, 1]) / 16
    return np.convolve(np.pad(places, 2, mode="edge"), kernel, mode="valid")
