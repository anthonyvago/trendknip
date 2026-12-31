"""Clip selection without AI (SPECIFICATION.md, 7.4).

Looks for stretches of whole sentences with a strong opening, a clear end, and one subject
in between. It measures that with lists of words, pauses, and how sentences refer to each
other (``language.py``). It understands nothing of what is said, so the interface labels
the result as "without AI", and a stretch that does not stand out is not offered at all.
Pure and deterministic: the same transcript gives the same clips. How well it works is
measured in docs/MOMENTS.md.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import accumulate, pairwise

from ..providers import ClipCandidate, DetectionConfig
from . import texts
from .language import Sentence, sentences
from .transcript import Transcript

PROVIDER_NAME = "quick"

#: Prefix of ``Clip.reason``; the interface translates the codes after it (docs/API.md).
REASON_PREFIX = "quick:"

#: Below this, a stretch is no better than ordinary talk.
MIN_SCORE = 50


@dataclass(frozen=True)
class Weights:
    """What counts for how much. Found with the sets in docs/MOMENTS.md."""

    base: float = 0
    # Of a stretch.
    begins: float = 19
    ends: float = 26
    opening: float = 12
    landing: float = 6.5
    peak: float = 36
    average: float = 1.5
    breaks: float = 21
    length: float = 6.5
    unfinished: float = 12
    # Of the place between two sentences.
    pause: float = 3.8
    novelty: float = 0.3
    shift: float = 0.37
    fade: float = 0.29
    tie: float = 0.33
    restart: float = 0.05


WEIGHTS = Weights()

#: How many sentences around a place show what the talk is about.
NEARBY = 3
#: The strongest sentences carry a story; the quiet ones in between are allowed.
PEAK_SENTENCES = 3
#: Below this, a stretch has nothing to say.
SOME_CONTENT = 0.1
#: With fewer sentences, there is no room for a beginning and an end.
FULL_STORY = 4
#: Longer than this is not better.
ENOUGH_S = 40

#: Somewhere between two clips, a subject has to end this clearly.
APART = 0.3


@dataclass(frozen=True)
class _Stretch:
    """Consecutive sentences, as positions in the list of sentences."""

    first: int
    last: int
    score: float


def select(transcript: Transcript, config: DetectionConfig) -> list[ClipCandidate]:
    """Return the best stretches that do not overlap, best first."""
    found = sentences(transcript)
    if not found:
        return []
    judge = _Judge(found, WEIGHTS)
    stretches = [
        stretch
        for stretch in judge.stretches(config.min_duration_s, config.max_duration_s)
        if stretch.score >= MIN_SCORE
    ]
    # The position breaks ties, so the order never depends on chance.
    stretches.sort(key=lambda stretch: (-stretch.score, stretch.first, stretch.last))

    chosen: list[_Stretch] = []
    for stretch in stretches:
        if len(chosen) == config.max_clips:
            break
        if all(judge.are_apart(stretch, other) for other in chosen):
            chosen.append(stretch)
    return [_candidate(found[s.first : s.last + 1], s, judge) for s in chosen]


# --------------------------------------------------------------------------
# Sentences
# --------------------------------------------------------------------------


def _weight(sentence: Sentence) -> float:
    """How much is at stake in a sentence, from 0 to 1."""
    if sentence.says_nothing:
        return 0.0
    words = sentence.vocabulary
    return min(
        1.0,
        0.35 * min(sentence.count(words.strong), 2)
        + 0.2 * min(sentence.count(words.contrast), 1)
        + 0.2 * min(sentence.numbers, 1)
        + 0.15 * min(sentence.count(words.viewer), 1)
        + 0.15 * sentence.is_question,
    )


def _opening(sentence: Sentence) -> float:
    """How well a sentence works as the first one, from -1 to 1."""
    if sentence.says_nothing:
        return -1.0
    words = sentence.vocabulary
    first = sentence.after_warming_up[0]
    score = (
        0.4 * sentence.is_question
        + 0.3 * min(sentence.count(words.strong), 2)
        + 0.2 * min(sentence.numbers, 1)
        + 0.2 * min(sentence.count(words.contrast), 1)
        + 0.2 * min(sentence.count(words.viewer), 1)
        + 0.2 * (first in words.personal)
        - 0.3 * (sentence.warm_up > 0)
        - 0.6 * (first in words.references)
        - 0.3 * (first in words.leaning)
        - 0.4 * (len(sentence.plain) < 4)
        - 0.2 * (sentence.end - sentence.start > 9)
    )
    return max(-1.0, min(1.0, score))


def _landing(sentence: Sentence) -> float:
    """How well a sentence works as the last one, from -1 to 1."""
    if sentence.says_nothing:
        return -1.0
    if sentence.is_question:
        return -0.5
    return _weight(sentence)


# --------------------------------------------------------------------------
# Stretches
# --------------------------------------------------------------------------


class _Judge:
    def __init__(self, found: list[Sentence], weights: Weights) -> None:
        self.sentences = found
        self.use = weights
        self.weights = [_weight(sentence) for sentence in found]
        self.openings = [_opening(sentence) for sentence in found]
        self.landings = [_landing(sentence) for sentence in found]
        # Running totals make every stretch a subtraction, also in a long video.
        self.weight_totals = _running(self.weights)
        gaps = [after.start - before.end for before, after in pairwise(found)]
        self.breath = sorted(gaps)[len(gaps) // 2] if gaps else 0.0
        self.separations = [self._separation(index) for index in range(len(gaps))]
        self.break_totals = _running(max(0.0, s - 0.2) for s in self.separations)

    # -- between two sentences ---------------------------------------------

    def _separation(self, index: int) -> float:
        """From 0 when a sentence goes on with the one before it, to 1 for something new."""
        before, after = self.sentences[index], self.sentences[index + 1]
        # A long pause is one that this speaker does not make after every sentence.
        usual = max(0.45, 1.3 * self.breath)
        pause = max(0.0, min(1.0, (after.start - before.end - usual) / 0.5))
        earlier = self.sentences[max(0, index - NEARBY + 1) : index + 1]
        later = self.sentences[index + 1 : index + 1 + NEARBY]
        shared = _subjects(earlier) & _subjects(later)
        tied = (
            after.leans_on_before
            or (before.is_question and not after.is_question)
            or bool(before.subjects & after.subjects)
        )
        use = self.use
        value = (
            use.pause * pause
            + use.novelty * (not shared)
            + use.shift * (after.shifts or after.says_nothing or before.says_nothing)
            + use.fade * abs(self._average(index - 2, index) - self._average(index + 1, index + 3))
            # Somebody opens a new subject without a pause.
            + use.restart * max(0.0, self.openings[index + 1]) * (not shared and not tied)
            - use.tie * tied * (1 - 0.5 * pause)
        )
        return max(0.0, min(1.0, value))

    def _separation_after(self, index: int) -> float:
        if index < 0 or index >= len(self.separations):
            return 1.0
        return self.separations[index]

    def are_apart(self, one: _Stretch, other: _Stretch) -> bool:
        """Two clips never share a sentence, and are not two halves of one story."""
        before, after = sorted((one, other), key=lambda stretch: stretch.first)
        between = [self._separation_after(i) for i in range(before.last, after.first)]
        return before.last < after.first and max(between) >= APART

    def _average(self, first: int, last: int) -> float:
        first, last = max(first, 0), min(last, len(self.sentences) - 1)
        return (self.weight_totals[last + 1] - self.weight_totals[first]) / (last - first + 1)

    # -- of a stretch --------------------------------------------------------

    def stretches(self, min_s: float, max_s: float) -> Iterator[_Stretch]:
        for first, opening in enumerate(self.sentences):
            if self.openings[first] <= -0.6:
                continue
            strongest: list[float] = []
            for last in range(first, len(self.sentences)):
                duration = self.sentences[last].end - opening.start
                if duration > max_s:
                    break
                strongest = sorted([*strongest, self.weights[last]])[-PEAK_SENTENCES:]
                if duration >= min_s:
                    peak = sum(strongest) / PEAK_SENTENCES
                    yield _Stretch(first, last, self._score(first, last, peak, duration))

    def _score(self, first: int, last: int, peak: float, duration: float) -> float:
        use = self.use
        count = last - first + 1
        score = (
            use.base
            # Talk about nothing can begin and end clearly too, so that needs content.
            + (
                use.begins * self._separation_after(first - 1)
                + use.ends * self._separation_after(last)
            )
            * min(1.0, peak / SOME_CONTENT)
            + use.opening * self.openings[first]
            + use.landing * self.landings[last]
            + use.peak * peak
            + use.average * self._average(first, last)
            + use.length * min(1.0, duration / ENOUGH_S)
            - use.breaks * (self.break_totals[last] - self.break_totals[first])
            - use.unfinished * max(0, FULL_STORY - count) / FULL_STORY
        )
        return max(0.0, min(100.0, score))

    def reasons(self, first: int, last: int) -> list[str]:
        opening = self.sentences[first]
        words = opening.vocabulary
        checks = {
            "question": opening.is_question,
            "number": opening.numbers > 0,
            "signal": opening.count(words.strong) > 0,
            "contrast": opening.count(words.contrast) > 0,
            "ending": self.landings[last] >= 0.35,
            "pause": self._separation_after(last) >= 0.6,
        }
        return [name for name, applies in checks.items() if applies] or ["length"]


def _subjects(near: list[Sentence]) -> frozenset[str]:
    return frozenset().union(*(sentence.subjects for sentence in near))


def _running(values: Iterable[float]) -> list[float]:
    return list(accumulate(values, initial=0.0))


def _candidate(inside: list[Sentence], stretch: _Stretch, judge: _Judge) -> ClipCandidate:
    written = texts.without_ai(inside)
    return ClipCandidate(
        start_word_index=inside[0].first,
        end_word_index=inside[-1].last,
        titles=written.titles,
        hook=inside[0].text,
        opening_text=written.opening_text,
        description=written.description,
        hashtags=[],
        score=round(stretch.score),
        reason=REASON_PREFIX + ",".join(judge.reasons(stretch.first, stretch.last)),
    )
