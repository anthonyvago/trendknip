"""Filler words that can be taken out of a clip (SPECIFICATION.md, 8.4).

"Um" and "uh", and the first of two of the same words when someone starts again. Only
where the sound drops to silence on both sides, so no half word stays behind. Whisper
leaves most of these words out of the text; those are not found here.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from . import quiet
from .timeline import Cut
from .transcript import SENTENCE_END, Word

_SOUND = re.compile(r"u+h*m+|u+h+|e+h+m*|eu+h+m*|e+r+m+")

#: Words that nobody says twice on purpose. Left out are "ja ja" and "heel heel", which are
#: meant, and pairs that can be right, such as "that that", "dat dat", and "als je je".
REPEATED = frozenset(
    "i the a and of to but we they you my ik de een en van maar wij met voor".split()  # noqa: SIM905
)
LANGUAGES = ("nl", "en", "")

#: How far the times of a word can be wrong, in seconds.
NEARBY_S = 0.15
#: The drop in the sound has to last this long, to put the cut in.
DROP_S = 0.06
#: From the edge of the drop to the cut. The fade at a join is shorter.
INSIDE_S = 0.02
#: What stays of a longer silence, as with a pause.
AFTER_WORD_S = 0.18
BEFORE_WORD_S = 0.12

Span = tuple[int, int]


@dataclass(frozen=True)
class Filler(Cut):
    """One or more words in a row, and the silence around them down to a breath."""

    #: Index of the first and the last word that disappears.
    word: int
    last_word: int
    text: str


def candidates(words: Sequence[Word], language: str) -> list[Span]:
    """Runs of words that say nothing, never at the very start or end."""
    if language not in LANGUAGES:
        return []
    plain = [re.sub(r"[^\w]", "", word.text).lower() for word in words]
    sounds = {
        index
        for index, word in enumerate(words)
        if _SOUND.fullmatch(plain[index]) and "?" not in word.text
    }

    def is_said_again(index: int) -> bool:
        if plain[index] not in REPEATED or SENTENCE_END.search(words[index].text):
            return False
        # "We, um, we" is one hesitation.
        after = next((i for i in range(index + 1, len(words)) if i not in sounds), None)
        return after is not None and plain[after] == plain[index]

    drop = [index for index in range(len(words)) if index in sounds or is_said_again(index)]
    runs: list[Span] = []
    for index in drop:
        if runs and runs[-1][1] == index - 1:
            runs[-1] = (runs[-1][0], index)
        else:
            runs.append((index, index))
    return [(first, last) for first, last in runs if first > 0 and last < len(words) - 1]


def find(words: Sequence[Word], runs: Sequence[Span], recording: quiet.Recording) -> list[Filler]:
    """The candidates that can be cut out cleanly."""
    limit = quiet.silence_limit(recording, [(word.start, word.end) for word in words])
    if limit is None:
        return []
    found = []
    for first, last in runs:
        before, after = words[first - 1], words[last + 1]
        start = _drop(recording, limit, before.end, words[first].start, last=True)
        end = _drop(recording, limit, words[last].end, after.start, last=False)
        if start is None or end is None or start[1] >= end[0]:
            continue
        cut_from = min(max(before.end + AFTER_WORD_S, start[0] + INSIDE_S), start[1] - INSIDE_S)
        cut_to = max(min(after.start - BEFORE_WORD_S, end[1] - INSIDE_S), end[0] + INSIDE_S)
        text = " ".join(word.text.strip() for word in words[first : last + 1]).strip(".,;: ")
        found.append(Filler(round(cut_from, 3), round(cut_to, 3), first, last, text))
    return found


def _drop(
    recording: quiet.Recording, limit: float, left: float, right: float, *, last: bool
) -> quiet.Span | None:
    """The silence between two words, the one closest to the filler."""
    begin = max(0.0, min(left, right) - NEARBY_S)
    volume = recording.volume((begin, max(left, right) + NEARBY_S), frame_s=quiet.HOP_S)
    calm = np.concatenate([[False], volume <= limit, [False]]).astype(np.int8)
    edges = np.flatnonzero(np.diff(calm)) * quiet.HOP_S
    spans = [
        (begin + float(start), begin + float(end))
        for start, end in zip(edges[::2], edges[1::2], strict=True)
        if end - start >= DROP_S - 1e-6
    ]
    if not spans:
        return None
    return spans[-1] if last else spans[0]
