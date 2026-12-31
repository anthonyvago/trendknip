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

BASE_SCORE = 15

#: A pause that sounds like the end of a part, and one that is just a breath.
LONG_PAUSE_S = 0.9
BREATH_S = 0.5

#: Every sentence has to earn its place: above this it adds something, below it, it drags.
ORDINARY = 0.22

#: Between two sentences that have nothing in common, but follow each other at once.
SLIGHT = 0.3
#: Somewhere between two clips, a subject has to end this clearly.
APART = 0.4
#: How many sentences show whether the talk is still about something.
NEARBY = 3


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
    judge = _Judge(found)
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
    if sentence.has_filler:
        return 0.0
    words = sentence.vocabulary
    return min(
        1.0,
        0.35 * min(sentence.count(words.strong), 2)
        + 0.2 * min(sentence.count(words.contrast), 1)
        + 0.2 * min(sentence.numbers, 1)
        + 0.15 * min(sentence.count(words.viewer), 1)
        + 0.25 * sentence.is_question,
    )


def _opening(sentence: Sentence) -> float:
    """How well a sentence works as the first one, from -1 to 1."""
    if sentence.has_filler or sentence.leans_on_before:
        return -1.0
    words = sentence.vocabulary
    score = (
        0.45 * sentence.is_question
        + 0.3 * min(sentence.count(words.strong), 2)
        + 0.25 * min(sentence.numbers, 1)
        + 0.2 * min(sentence.count(words.contrast), 1)
        + 0.2 * min(sentence.count(words.viewer), 1)
        + 0.15 * (sentence.plain[0] in words.personal)
    )
    if len(sentence.plain) < 4 or sentence.end - sentence.start > 9:
        score -= 0.4
    return min(1.0, score)


def _landing(sentence: Sentence) -> float:
    """How well a sentence works as the last one, from -1 to 1."""
    if sentence.has_filler or sentence.is_question:
        return -1.0
    return _weight(sentence)


def _apart(before: Sentence, after: Sentence) -> float:
    """How long the pause between two sentences is, from 0 to 1."""
    pause = after.start - before.end
    return max(0.0, min(1.0, (pause - BREATH_S) / (LONG_PAUSE_S - BREATH_S)))


def _separation(before: Sentence, after: Sentence) -> float:
    """From 0 when a sentence goes on with the one before it, to 1 for something new."""
    apart = _apart(before, after)
    if after.has_filler:
        return 0.6 + 0.4 * apart
    if after.leans_on_before or before.is_question or before.subjects & after.subjects:
        return 0.25 * apart
    if set(after.plain[:6]) & after.vocabulary.ties:
        return 0.6 * apart
    return SLIGHT + (1 - SLIGHT) * apart


# --------------------------------------------------------------------------
# Stretches
# --------------------------------------------------------------------------


class _Judge:
    def __init__(self, found: list[Sentence]) -> None:
        self.sentences = found
        self.weights = [_weight(sentence) for sentence in found]
        self.openings = [_opening(sentence) for sentence in found]
        self.landings = [_landing(sentence) for sentence in found]
        # Running totals make every stretch a subtraction, also in a long video.
        self.weight_totals = _running(self.weights)
        self.separations = [
            max(_separation(a, b), _apart(a, b) * self._fades(index))
            for index, (a, b) in enumerate(pairwise(found))
        ]
        self.break_totals = _running(max(0.0, s - SLIGHT) for s in self.separations)

    def stretches(self, min_s: float, max_s: float) -> Iterator[_Stretch]:
        for first, opening in enumerate(self.sentences):
            if self.openings[first] < 0:
                continue
            for last in range(first, len(self.sentences)):
                duration = self.sentences[last].end - opening.start
                if duration > max_s:
                    break
                if duration >= min_s:
                    yield _Stretch(first, last, self._score(first, last))

    def _score(self, first: int, last: int) -> float:
        count = last - first + 1
        content = self._average(first, last)
        breaks = self.break_totals[last] - self.break_totals[first]
        score = (
            BASE_SCORE
            + 22 * self.openings[first]
            + 12 * self.landings[last]
            + 45 * (content - ORDINARY)
            - 45 * breaks
            # It starts and ends where the subject does, and not in the middle of it.
            # Nothing can be a whole subject too, so this only counts with content.
            + (28 * self._separation_after(last) + 22 * self._separation_after(first - 1))
            * min(1.0, content / ORDINARY)
            # A few sentences more of the same quality tell more.
            + 1.5 * min(count, 8)
        )
        return max(0.0, min(100.0, score))

    def are_apart(self, one: _Stretch, other: _Stretch) -> bool:
        """Two clips never share a sentence, and are not two halves of one story."""
        before, after = sorted((one, other), key=lambda stretch: stretch.first)
        between = [self._separation_after(i) for i in range(before.last, after.first)]
        return before.last < after.first and max(between) >= APART

    def _average(self, first: int, last: int) -> float:
        first, last = max(first, 0), min(last, len(self.sentences) - 1)
        return (self.weight_totals[last + 1] - self.weight_totals[first]) / (last - first + 1)

    def _fades(self, index: int) -> float:
        """From 0 to 1: after this sentence, the talk is about nothing anymore."""
        before = self._average(index - NEARBY + 1, index)
        after = self._average(index + 1, index + NEARBY)
        return max(0.0, min(1.0, max((before - after) / 0.25, 1 - after / ORDINARY)))

    def _separation_after(self, index: int) -> float:
        """How well a subject ends here: 0 for no better than after any other sentence."""
        if index < 0 or index >= len(self.separations):
            return 1.0
        return max(0.0, self.separations[index] - SLIGHT) / (1 - SLIGHT)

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
