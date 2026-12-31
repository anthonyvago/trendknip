"""Clip boundary refinement.

A proposal is a range of words that ends with the point of the story. Turning that into a
cut that sounds deliberate takes three passes:

1. **Sentence snap** — move the edges to sentence boundaries, so a clip never opens or
   closes mid-thought.
2. **Length** — the end stays where the point is. A range that is too long starts later;
   one that is too short is dropped. Nothing is ever added to fill a clip, and no ending is
   ever cut off.
3. **Silence alignment** — nudge both edges into a measured audio trough.

Step 3 is what a fixed ±0.25s pad can't do. Padding by a constant clips breaths
and plosives, because the gap before a word varies with how the speaker breathes.
Cutting inside actual silence is where a human editor would put the blade.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from .language import sentences
from .prepare import Silence
from .transcript import Transcript

log = logging.getLogger(__name__)

#: How many words either side of the model's guess we'll search for a boundary.
SENTENCE_SEARCH_WORDS = 12

#: Fallback padding when no silence is measurable near the boundary.
FALLBACK_LEAD_S = 0.25
FALLBACK_TAIL_S = 0.35

#: How far from a boundary we'll look for a usable silence.
SILENCE_SEARCH_RADIUS_S = 0.75

#: How far into the silence before the first word the clip should start.
#: Enough to catch the breath before speech without a dead beat at the front.
SILENCE_LEAD_S = 0.12
#: How long to hold after the last word before cutting.
SILENCE_TAIL_S = 0.28

#: Never cut closer than this to the edge of a detected silence — silence
#: detection has hysteresis, and the true edge sits slightly inside.
SILENCE_MARGIN_S = 0.04


@dataclass
class Boundary:
    start_s: float
    end_s: float
    start_word: int
    end_word: int

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def refine(
    transcript: Transcript,
    start_word: int,
    end_word: int,
    *,
    silences: list[Silence] | None = None,
    min_duration_s: float = 8.0,
    max_duration_s: float = 90.0,
    media_duration_s: float | None = None,
) -> Boundary | None:
    """Refine a proposed word range into a cuttable boundary.

    Returns None when the range does not fit the allowed length with its own ending.
    """
    words = transcript.words
    if not words:
        return None

    last_index = len(words) - 1
    start_word = snap_start_to_sentence(transcript, max(0, min(start_word, last_index)))
    end_word = snap_end_to_sentence(transcript, max(0, min(end_word, last_index)))

    later = _start_that_fits(transcript, start_word, end_word, max_duration_s)
    if later is None:
        return None
    start_word = later

    speech_start, speech_end = transcript.time_range(start_word, end_word)
    start_s = align_start(speech_start, silences or [])
    end_s = align_end(speech_end, silences or [])

    # A breath, but nothing of the words around the clip.
    if start_word > 0:
        start_s = max(start_s, min(words[start_word - 1].end, speech_start))
    if end_word < last_index:
        end_s = min(end_s, max(words[end_word + 1].start, speech_end))
    # Also not past the video and the longest length. Give up breath for that, never a word.
    if media_duration_s:
        end_s = min(end_s, media_duration_s)
    end_s = max(speech_end, min(end_s, start_s + max_duration_s))
    start_s = max(0.0, start_s, end_s - max_duration_s)

    if end_s - start_s < min_duration_s:
        return None
    return Boundary(start_s=start_s, end_s=end_s, start_word=start_word, end_word=end_word)


def _start_that_fits(
    transcript: Transcript, start_word: int, end_word: int, max_duration_s: float
) -> int | None:
    """The proposed start, or else the first good sentence from where the end fits."""
    words = transcript.words
    if end_word <= start_word:
        return None
    if words[end_word].end - words[start_word].start <= max_duration_s:
        return start_word
    for sentence in sentences(transcript):
        if (
            start_word < sentence.first < end_word
            and words[end_word].end - sentence.start <= max_duration_s
            and not (sentence.has_filler or sentence.leans_on_before)
        ):
            return sentence.first
    return None


# --------------------------------------------------------------------------
# Sentence snapping
# --------------------------------------------------------------------------


def snap_start_to_sentence(transcript: Transcript, index: int) -> int:
    """Move ``index`` to the first word of the nearest sentence.

    A word starts a sentence if the word before it ended one. Index 0 always
    qualifies. Ties prefer moving earlier, since starting slightly wide is
    recoverable while clipping the hook is not.
    """
    if index <= 0:
        return 0

    for offset in range(SENTENCE_SEARCH_WORDS + 1):
        for candidate in (index - offset, index + offset):
            if candidate <= 0:
                return 0
            if candidate >= len(transcript.words):
                continue
            if transcript.words[candidate - 1].ends_sentence:
                return candidate

    return index


def snap_end_to_sentence(transcript: Transcript, index: int) -> int:
    """Move ``index`` to the last word of the nearest sentence.

    Ties prefer moving later — ending on the complete thought rather than
    truncating it.
    """
    last_index = len(transcript.words) - 1
    if index >= last_index:
        return last_index

    for offset in range(SENTENCE_SEARCH_WORDS + 1):
        for candidate in (index + offset, index - offset):
            if candidate >= last_index:
                return last_index
            if candidate < 0:
                continue
            if transcript.words[candidate].ends_sentence:
                return candidate

    return index


# --------------------------------------------------------------------------
# Silence alignment
# --------------------------------------------------------------------------


def align_start(start_s: float, silences: list[Silence]) -> float:
    """Pull the clip start back into the silence preceding the first word."""
    silence = _silence_ending_near(start_s, silences)
    if silence is None:
        return max(0.0, start_s - FALLBACK_LEAD_S)

    # A silence shorter than twice the margin can't accommodate it; clamping to
    # the silence's own end keeps the cut out of the preceding word, which is
    # the point of aligning at all.
    earliest = min(silence.start + SILENCE_MARGIN_S, silence.end)
    preferred = silence.end - SILENCE_LEAD_S
    return max(0.0, max(earliest, min(preferred, start_s)))


def align_end(end_s: float, silences: list[Silence]) -> float:
    """Push the clip end into the silence following the last word."""
    silence = _silence_starting_near(end_s, silences)
    if silence is None:
        return end_s + FALLBACK_TAIL_S

    latest = max(silence.end - SILENCE_MARGIN_S, silence.start)
    preferred = silence.start + SILENCE_TAIL_S
    return max(end_s, min(preferred, latest))


def _silence_ending_near(t: float, silences: list[Silence]) -> Silence | None:
    """Find the silence whose end sits closest to ``t``, within the radius."""
    best: Silence | None = None
    best_distance = SILENCE_SEARCH_RADIUS_S
    for silence in silences:
        distance = abs(silence.end - t)
        if distance <= best_distance:
            best_distance = distance
            best = silence
    return best


def _silence_starting_near(t: float, silences: list[Silence]) -> Silence | None:
    """Find the silence whose start sits closest to ``t``, within the radius."""
    best: Silence | None = None
    best_distance = SILENCE_SEARCH_RADIUS_S
    for silence in silences:
        distance = abs(silence.start - t)
        if distance <= best_distance:
            best_distance = distance
            best = silence
    return best
