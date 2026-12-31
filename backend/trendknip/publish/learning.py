"""Compares the user's own published clips with each other.

Only with figures the user typed in from YouTube Studio. The rules for the API of
YouTube do not allow new figures made from its data (SPECIFICATION.md, 9.7).

The comparison is meant to prevent wrong conclusions more than to find patterns: with
so few clips most differences are chance.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from statistics import median
from typing import Literal, get_args

from ..db.results_store import Result

#: Fewer clips say nothing.
ENOUGH = 20
#: After that, the app only looks again with this many more. Somebody who looks after every
#: clip finds a difference by chance sooner or later.
STEP = 10
#: With fewer in a group, no difference at 20 clips can be clear.
SMALLEST_GROUP = 6
#: How often chance alone may give a difference like this, for one trait at one moment.
#: Seven traits at 20, 30, 40 ... clips are many chances. With this limit, chance gives
#: 2 of 100 channels any clear difference by 100 clips, and 4 or 5 of 100 by 200 clips.
#: That was simulated; ``test_results.py`` repeats a smaller part.
CHANCE = 0.001
#: Two groups count as made at different times when one is older in this share of all pairs.
OLDER = 0.75

Metric = Literal["viewed_percent", "average_percent"]
METRICS: tuple[Metric, ...] = get_args(Metric)
Group = Literal["first", "second"]
Verdict = Literal["too_few", "unclear", Group]


@dataclass(frozen=True)
class Comparison:
    """Two groups of clips. ``first`` and ``second`` say which one did better."""

    subject: str
    metric: Metric
    verdict: Verdict
    first_count: int
    second_count: int
    first_median: float | None = None
    second_median: float | None = None
    #: Where the groups are split, for a trait that is a number.
    split: float | None = None
    #: The group that is mostly older. Then something else may have changed in the meantime.
    older: Group | None = None


#: The trait as yes or no, or None when that is not known. The first group has it.
_YES_NO: list[tuple[str, Metric, Callable[[Result], bool | None]]] = [
    ("question", "viewed_percent", lambda r: r.traits.opens_with_question),
    ("opening", "viewed_percent", lambda r: r.traits.opens_well),
    ("text", "viewed_percent", lambda r: r.traits.text_on_screen),
    ("voice", "average_percent", lambda r: r.traits.own_voice),
    ("pauses", "average_percent", lambda r: r.traits.pauses_cut),
]
#: The trait as a number, or None when the clip has none. The first group has the lower half.
_NUMBERS: list[tuple[str, Metric, Callable[[Result], float | None]]] = [
    ("length", "average_percent", lambda r: r.traits.duration_s),
    ("score", "viewed_percent", lambda r: r.traits.score),
]


def compare(results: list[Result]) -> list[Comparison]:
    """One comparison per trait, for the clips of one channel in the order of their figures."""
    found = []
    for subject, metric, has in _YES_NO:
        usable = _with(results, metric)
        first = [r for r in usable if has(r) is True]
        second = [r for r in usable if has(r) is False]
        found.append(_compare(subject, metric, first, second))
    for subject, metric, number in _NUMBERS:
        known = [(n, r) for r in _with(results, metric) if (n := number(r)) is not None]
        split = median([n for n, _ in known]) if known else None
        first = [r for n, r in known if split is not None and n < split]
        second = [r for n, r in known if split is not None and n >= split]
        found.append(_compare(subject, metric, first, second, split))
    return found


def filled(results: list[Result]) -> int:
    """How many clips have a figure that is compared."""
    return max(sum(getattr(r.figures, metric) is not None for r in results) for metric in METRICS)


def _with(results: list[Result], metric: Metric) -> list[Result]:
    """The clips with the figure, up to the last moment to look."""
    usable = [r for r in results if getattr(r.figures, metric) is not None]
    return usable[: len(usable) // STEP * STEP]


def _compare(
    subject: str,
    metric: Metric,
    first: list[Result],
    second: list[Result],
    split: float | None = None,
) -> Comparison:
    counts = (len(first), len(second))
    if sum(counts) < ENOUGH or min(counts) < SMALLEST_GROUP:
        return Comparison(subject, metric, "too_few", *counts, split=split)
    values = [[float(getattr(r.figures, metric)) for r in group] for group in (first, second)]
    verdict: Verdict = "unclear"
    lead = _lead(*values)
    if chance_of(*values) <= CHANCE and lead != 0:
        verdict = "first" if lead > 0 else "second"
    medians = (median(values[0]), median(values[1]))
    return Comparison(
        subject, metric, verdict, *counts, *medians, split=split, older=_older(first, second)
    )


def _older(first: list[Result], second: list[Result]) -> Group | None:
    times = [
        [datetime.fromisoformat(r.traits.made_at).timestamp() for r in group if r.traits.made_at]
        for group in (first, second)
    ]
    pairs = len(times[0]) * len(times[1])
    # Newer in 75% of the pairs and older in 25% makes a lead of 50%.
    if not pairs or abs(lead := _lead(*times) / pairs) < 2 * OLDER - 1:
        return None
    return "second" if lead > 0 else "first"


def _lead(first: list[float], second: list[float]) -> float:
    """How often the first group wins minus how often it loses, over all pairs."""
    return sum((a > b) - (a < b) for a in first for b in second)


def chance_of(first: list[float], second: list[float]) -> float:
    """Two-sided Mann-Whitney U test with the usual correction for ties.

    It compares ranks, so one clip that went far above the rest does not decide.
    """
    n, m = len(first), len(second)
    total = n + m
    values = [*first, *second]
    ties = sum(count**3 - count for count in (values.count(v) for v in set(values)))
    variance = n * m / 12 * ((total + 1) - ties / (total * (total - 1)))
    if variance == 0:
        return 1.0
    # The lead is twice the distance of U to its mean.
    distance = max(abs(_lead(first, second)) / 2 - 0.5, 0)
    return math.erfc(distance / math.sqrt(2 * variance))
