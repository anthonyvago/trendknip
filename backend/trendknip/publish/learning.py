"""Compares the user's own published clips with each other.

Only with figures the user typed in from YouTube Studio. The rules for the API of
YouTube do not allow new figures made from its data (SPECIFICATION.md, 9.7).

The comparison is meant to prevent wrong conclusions more than to find patterns: with
ten clips most differences are chance.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from statistics import median
from typing import Literal

from ..db.results_store import Result

#: Fewer clips say nothing.
ENOUGH = 10
#: The smallest group that is worth comparing.
SMALLEST_GROUP = 4
#: How often chance alone may give a difference like this. Strict, because seven traits are
#: compared at a time.
CHANCE = 0.02

Metric = Literal["viewed_percent", "average_percent"]
Verdict = Literal["too_few", "unclear", "first", "second"]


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


#: The trait as yes or no, or None when that is not known. The first group has it.
_YES_NO: list[tuple[str, Metric, Callable[[Result], bool | None]]] = [
    ("question", "viewed_percent", lambda r: r.traits.opens_with_question),
    ("opening", "viewed_percent", lambda r: r.traits.opens_well),
    ("text", "viewed_percent", lambda r: r.traits.text_on_screen),
    ("voice", "average_percent", lambda r: r.traits.own_voice),
    ("pauses", "average_percent", lambda r: r.traits.without_pauses),
]
#: The trait as a number, or None when the clip has none. The first group has the lower half.
_NUMBERS: list[tuple[str, Metric, Callable[[Result], float | None]]] = [
    ("length", "average_percent", lambda r: r.traits.duration_s),
    ("score", "viewed_percent", lambda r: r.traits.score),
]


def compare(results: list[Result]) -> list[Comparison]:
    """One comparison per trait, for the clips of one channel."""
    found = []
    for subject, metric, has in _YES_NO:
        usable = _with(results, metric)
        first = [_value(r, metric) for r in usable if has(r) is True]
        second = [_value(r, metric) for r in usable if has(r) is False]
        found.append(_compare(subject, metric, first, second))
    for subject, metric, number in _NUMBERS:
        pairs = [(number(r), _value(r, metric)) for r in _with(results, metric)]
        known = [(trait, value) for trait, value in pairs if trait is not None]
        split = median([trait for trait, _ in known]) if known else None
        first = [value for trait, value in known if split is not None and trait < split]
        second = [value for trait, value in known if split is not None and trait >= split]
        found.append(_compare(subject, metric, first, second, split))
    return found


def _with(results: list[Result], metric: Metric) -> list[Result]:
    return [r for r in results if getattr(r.figures, metric) is not None]


def _value(result: Result, metric: Metric) -> float:
    return float(getattr(result.figures, metric))


def _compare(
    subject: str,
    metric: Metric,
    first: list[float],
    second: list[float],
    split: float | None = None,
) -> Comparison:
    counts = (len(first), len(second))
    if sum(counts) < ENOUGH or min(counts) < SMALLEST_GROUP:
        return Comparison(subject, metric, "too_few", *counts, split=split)
    verdict: Verdict = "unclear"
    lead = _lead(first, second)
    if chance_of(first, second) <= CHANCE and lead != 0:
        verdict = "first" if lead > 0 else "second"
    return Comparison(subject, metric, verdict, *counts, median(first), median(second), split)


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
