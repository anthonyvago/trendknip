"""Clip selection without AI (SPECIFICATION.md, 7.4).

Scores blocks of whole sentences on things that can be measured: length, pace,
questions, numbers, silences, and words that often open a strong moment. It
understands nothing of what is said, so the interface labels the result as
"without AI". Pure and deterministic: the same transcript gives the same clips.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import accumulate
from statistics import median

from ..providers import ClipCandidate, DetectionConfig
from .prepare import Silence
from .transcript import Transcript, Word

PROVIDER_NAME = "quick"

#: Prefix of ``Clip.reason``; the interface translates the codes after it (docs/API.md).
REASON_PREFIX = "quick:"

#: Speakers without punctuation, or a model that leaves it out, would otherwise
#: give one endless sentence.
MAX_SENTENCE_WORDS = 40
#: A pause this long ends a sentence even without punctuation.
SENTENCE_PAUSE_S = 1.0

MAX_TITLE_CHARS = 60
MAX_HOOK_CHARS = 120

BASE_SCORE = 40


@dataclass(frozen=True)
class _Vocabulary:
    #: Words that often announce something worth hearing.
    signals: frozenset[str]
    #: Numbers written as words. "One" is left out: it is mostly not a number.
    numbers: frozenset[str]
    #: Openers that lean on what was said before.
    weak_starts: frozenset[str]
    #: Greetings and housekeeping.
    housekeeping: frozenset[str]


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


_DUTCH = _Vocabulary(
    signals=_words(
        "waarom geheim fout fouten nooit altijd niemand iedereen belangrijkste beste slechtste "
        "tip truc probleem oplossing eindelijk plotseling ineens ongelooflijk bizar verrassend "
        "gevaarlijk gratis onthoud stop eerlijk waarheid mythe verschil resultaat ontdekte"
    ),
    numbers=_words(
        "twee drie vier vijf zes zeven acht negen tien twintig dertig veertig vijftig honderd "
        "duizend miljoen miljard procent helft dubbel"
    ),
    weak_starts=_words(
        "en maar dus want of ook daarom daardoor toen dat die deze dit hij zij ze ja nee nou eh uh"
    ),
    housekeeping=_words(
        "welkom abonneer abonneren sponsor gesponsord kanaal aflevering kortingscode linkje reclame"
    ),
)

_ENGLISH = _Vocabulary(
    signals=_words(
        "why secret mistake mistakes never always nobody everyone everybody biggest best worst "
        "tip trick problem solution finally suddenly incredible crazy surprising dangerous free "
        "remember stop honestly truth myth difference result discovered"
    ),
    numbers=_words(
        "two three four five six seven eight nine ten twenty thirty forty fifty hundred thousand "
        "million billion percent half double"
    ),
    weak_starts=_words(
        "and but so because or also then that this these those he she they it yeah yes no well "
        "um uh"
    ),
    housekeeping=_words(
        "welcome subscribe sponsor sponsored channel episode discount code link advertisement"
    ),
)

_BOTH = _Vocabulary(
    signals=_DUTCH.signals | _ENGLISH.signals,
    numbers=_DUTCH.numbers | _ENGLISH.numbers,
    weak_starts=_DUTCH.weak_starts | _ENGLISH.weak_starts,
    housekeeping=_DUTCH.housekeeping | _ENGLISH.housekeeping,
)

_VOCABULARIES = {"nl": _DUTCH, "en": _ENGLISH}


@dataclass(frozen=True)
class _Sentence:
    first: int
    last: int
    start: float
    end: float
    is_question: bool
    numbers: int
    signals: int
    housekeeping: int
    weak_start: bool


@dataclass(frozen=True)
class _Block:
    """Consecutive sentences, as positions in the list of sentences."""

    first: int
    last: int
    score: float
    reasons: tuple[str, ...]


def select(
    transcript: Transcript, silences: list[Silence], config: DetectionConfig
) -> list[ClipCandidate]:
    """Return the best blocks that do not overlap, best first."""
    vocabulary = _VOCABULARIES.get(transcript.language, _BOTH)
    sentences = [
        _measure(transcript.words, first, last, vocabulary)
        for first, last in _sentences(transcript.words)
    ]
    if not sentences:
        return []

    scorer = _Scorer(sentences, silences, config)
    # The position breaks ties, so the order never depends on chance.
    ranked = sorted(scorer.blocks(), key=lambda block: (-block.score, block.first, block.last))

    chosen: list[_Block] = []
    for block in ranked:
        if len(chosen) == config.max_clips:
            break
        if all(block.last < other.first or block.first > other.last for other in chosen):
            chosen.append(block)
    return [_candidate(transcript, sentences[b.first : b.last + 1], b) for b in chosen]


# --------------------------------------------------------------------------
# Sentences
# --------------------------------------------------------------------------


def _sentences(words: list[Word]) -> Iterator[tuple[int, int]]:
    """Yield the first and last word index of every sentence."""
    first = 0
    for index, word in enumerate(words):
        is_last = index == len(words) - 1
        if (
            is_last
            or word.ends_sentence
            or words[index + 1].start - word.end >= SENTENCE_PAUSE_S
            or index - first + 1 >= MAX_SENTENCE_WORDS
        ):
            yield first, index
            first = index + 1


def _measure(words: list[Word], first: int, last: int, vocabulary: _Vocabulary) -> _Sentence:
    plain = [_plain(word.text) for word in words[first : last + 1]]
    return _Sentence(
        first=first,
        last=last,
        start=words[first].start,
        end=words[last].end,
        is_question="?" in words[last].text,
        numbers=sum(text in vocabulary.numbers or text[:1].isdigit() for text in plain),
        signals=sum(text in vocabulary.signals for text in plain),
        housekeeping=sum(text in vocabulary.housekeeping for text in plain),
        weak_start=plain[0] in vocabulary.weak_starts,
    )


_NOT_WORD = re.compile(r"[^\w]+")


def _plain(text: str) -> str:
    return _NOT_WORD.sub("", text).lower()


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------


class _Scorer:
    def __init__(
        self, sentences: list[_Sentence], silences: list[Silence], config: DetectionConfig
    ) -> None:
        self.sentences = sentences
        self.min_s = config.min_duration_s
        self.max_s = config.max_duration_s
        # Long enough to tell something, short enough to hold attention.
        self.ideal_s = self.min_s + (self.max_s - self.min_s) * 0.3
        self.pace = median(_pace(s.last - s.first + 1, s.end - s.start) for s in sentences)

        self.silences = silences
        self.silence_starts = [silence.start for silence in silences]
        # Running totals make every block a subtraction, also in a long video.
        self.silence_totals = _running(silence.duration for silence in silences)
        self.numbers = _running(s.numbers for s in sentences)
        self.signals = _running(s.signals for s in sentences)
        self.questions = _running(s.is_question for s in sentences)
        self.housekeeping = _running(s.housekeeping for s in sentences)

    def blocks(self) -> Iterator[_Block]:
        for first, opening in enumerate(self.sentences):
            for last in range(first, len(self.sentences)):
                duration = self.sentences[last].end - opening.start
                if duration > self.max_s:
                    break
                if duration >= self.min_s:
                    yield self._score(first, last, duration)

    def _score(self, first: int, last: int, duration: float) -> _Block:
        opening, closing = self.sentences[first], self.sentences[last]
        score = float(BASE_SCORE)
        reasons: list[str] = []

        if opening.is_question:
            score += 18
            reasons.append("question")
        elif _between(self.questions, first, last):
            score += 7
            reasons.append("question")

        if numbers := _between(self.numbers, first, last):
            score += min(10, 4 * numbers) + (4 if opening.numbers else 0)
            reasons.append("number")

        if signals := _between(self.signals, first, last):
            score += min(12, 4 * signals) + (4 if opening.signals else 0)
            reasons.append("signal")

        relative_pace = _pace(closing.last - opening.first + 1, duration) / self.pace
        score += max(-10.0, min(10.0, (relative_pace - 1) * 40))
        if relative_pace >= 1.1:
            reasons.append("pace")

        silence = self._silence_before(closing.end) - self._silence_before(opening.start)
        silent_share = silence / duration
        score -= min(15.0, max(0.0, silent_share - 0.15) * 50)

        if self._has_pause_around(first, last):
            score += 6
            reasons.append("pause")

        distance = abs(duration - self.ideal_s) / max(self.ideal_s - self.min_s, 1.0)
        score += 6 * (1 - min(distance, 1.0))

        if opening.weak_start:
            score -= 12
        score -= min(20, 10 * _between(self.housekeeping, first, last))

        # Without a stronger reason, the clip was chosen for being a complete
        # block of a good length.
        return _Block(first, last, max(0.0, min(100.0, score)), tuple(reasons) or ("length",))

    def _silence_before(self, time: float) -> float:
        """Seconds of silence between the start of the video and ``time``."""
        count = bisect_left(self.silence_starts, time)
        if count == 0:
            return 0.0
        still_going = max(0.0, self.silences[count - 1].end - time)
        return self.silence_totals[count] - still_going

    def _has_pause_around(self, first: int, last: int) -> bool:
        """A pause on both sides suggests a complete thought."""
        before = first == 0 or self._gap(first - 1) >= 0.5
        after = last == len(self.sentences) - 1 or self._gap(last) >= 0.5
        return before and after

    def _gap(self, index: int) -> float:
        return self.sentences[index + 1].start - self.sentences[index].end


def _pace(words: int, seconds: float) -> float:
    return words / max(seconds, 0.1)


def _running(values: Iterable[float]) -> list[float]:
    return list(accumulate(values, initial=0))


def _between(totals: list[float], first: int, last: int) -> int:
    return int(totals[last + 1] - totals[first])


# --------------------------------------------------------------------------
# Texts
# --------------------------------------------------------------------------


def _candidate(transcript: Transcript, sentences: list[_Sentence], block: _Block) -> ClipCandidate:
    title = max(sentences, key=_title_strength)
    opening = sentences[0]
    return ClipCandidate(
        start_word_index=opening.first,
        end_word_index=sentences[-1].last,
        title=_shorten(
            transcript.text_between(title.first, title.last).rstrip(".,;:"), MAX_TITLE_CHARS
        ),
        hook=_shorten(transcript.text_between(opening.first, opening.last), MAX_HOOK_CHARS),
        score=round(block.score),
        reason=REASON_PREFIX + ",".join(block.reasons),
    )


def _title_strength(sentence: _Sentence) -> tuple[int, int]:
    """The most telling sentence; the earliest one wins a tie."""
    strength = (
        3 * sentence.is_question
        + 2 * min(sentence.signals, 2)
        + min(sentence.numbers, 2)
        - 2 * sentence.weak_start
        - 3 * bool(sentence.housekeeping)
    )
    # A title of one or two words says too little.
    return (strength if sentence.last - sentence.first >= 2 else -10, -sentence.first)


def _shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
