"""How a clip opens, for somebody who sees it without knowing the video."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Literal, get_args

from ..db.models import Clip
from .editing import transcript_file
from .language import Sentence, sentences
from .transcript import Transcript

Warning = Literal["filler", "silence", "unclear", "slow"]

#: The part in which a viewer decides to stay.
FIRST_S = 3.0
#: Without speech for this long, it seems that nothing happens.
SILENCE_S = 0.6
#: The first sentence takes too long to get to its point.
LONG_SENTENCE_S = 9.0
MIN_WORDS_IN_FIRST_S = 5

#: How far in to look for a better start, and what has to be left of the clip.
SEARCH_S = 15.0
MIN_REST_S = 8.0


@dataclass(frozen=True)
class Opening:
    text: str
    warnings: tuple[Warning, ...] = ()
    #: A sentence a little later that opens without any of these.
    better_start_word: int | None = None


def of_clip(clip: Clip) -> Opening:
    file = transcript_file(clip.job_id)
    try:
        found = _load(file, file.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError, TypeError):
        return Opening(clip.hook)
    return judge(
        found, clip.start_word, clip.end_word, start_s=clip.start_s, payoff_word=clip.payoff_word
    )


@lru_cache(maxsize=4)
def _load(transcript: Path, _changed: int) -> tuple[Sentence, ...]:
    return tuple(sentences(Transcript.load(transcript)))


def judge(
    found: Sequence[Sentence],
    start_word: int,
    end_word: int,
    *,
    start_s: float,
    payoff_word: int | None = None,
) -> Opening:
    inside = [s for s in found if s.last >= start_word and s.first <= end_word]
    if not inside:
        return Opening("")
    first = _from(inside[0], start_word)
    warnings = _warnings(first, inside, start_s)
    if start_word > inside[0].first:
        warnings.add("unclear")  # in the middle of a sentence

    better = None
    if warnings:
        # After the point there is no clip left.
        until = end_word if payoff_word is None else min(payoff_word, end_word)
        better = next(
            (
                sentence.first
                for index, sentence in enumerate(inside[1:], start=1)
                if sentence.start - first.start <= SEARCH_S
                and inside[-1].end - sentence.start >= MIN_REST_S
                and sentence.last < until
                and not _warnings(sentence, inside[index:], sentence.start)
            ),
            None,
        )
    return Opening(first.text, tuple(w for w in get_args(Warning) if w in warnings), better)


def _from(sentence: Sentence, start_word: int) -> Sentence:
    if start_word <= sentence.first:
        return sentence
    words = sentence.words[start_word - sentence.first :]
    return replace(sentence, first=start_word, words=words)


def _warnings(first: Sentence, following: Sequence[Sentence], start_s: float) -> set[Warning]:
    """``following`` starts with the sentence that ``first`` is (the rest of)."""
    warnings: set[Warning] = set()
    if first.says_nothing or first.warm_up:
        warnings.add("filler")
    if first.leans_on_before:
        warnings.add("unclear")

    spoken = [w for s in (first, *following[1:]) for w in s.words if w.start < start_s + FIRST_S]
    ends = [start_s, *(word.end for word in spoken)]
    starts = [*(word.start for word in spoken), start_s + FIRST_S]
    if any(start - end >= SILENCE_S for end, start in zip(ends, starts, strict=True)):
        warnings.add("silence")
    elif len(spoken) < MIN_WORDS_IN_FIRST_S:
        warnings.add("slow")
    if first.end - first.start > LONG_SENTENCE_S:
        warnings.add("slow")
    return warnings
