"""Pauses in the speech that can be taken out of a clip (SPECIFICATION.md, 8.4).

A pause only counts where two things agree: no word is spoken, and the sound is silent.
A gap between words can hold laughter or music, and a silence can be the quiet part of a
word.
"""

from __future__ import annotations

import json
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..db.models import Clip, ClipEdit
from .editing import transcript_file
from .prepare import Silence
from .timeline import Cut, Timeline
from .transcript import Transcript, Word

#: How long a silence has to be, in seconds.
SHORT_S = 0.5
LONG_S = 1.0

#: What stays of it after the last word and before the next one: a normal breath.
AFTER_WORD_S = 0.18
BEFORE_WORD_S = 0.12

#: When this much of the speech itself counts as silent, the recording is so soft that
#: silence says nothing. Laughter would count as silent too.
TOO_SOFT = 0.5

#: Raise this when the same clip would be cut differently, so old exports are not current.
VERSION = 1


@dataclass(frozen=True)
class Pause(Cut):
    """The part that disappears. The breath around it is already left out."""

    #: Index of the word after the pause. One gap between words can hold two pauses, for
    #: example with a cough in between; they belong together.
    word: int
    long: bool


def find(words: list[Word], silences: list[Silence]) -> list[Pause]:
    silences = sorted(silences, key=lambda silence: silence.start)
    if _too_soft(words, silences):
        return []

    ends = [silence.end for silence in silences]
    pauses: list[Pause] = []
    spoken_until = words[0].end if words else 0.0
    for index, word in enumerate(words[1:], start=1):
        for silence in _between(silences, ends, spoken_until, word.start):
            start, end = max(silence.start, spoken_until), min(silence.end, word.start)
            if end - start >= SHORT_S:
                pauses.append(
                    Pause(
                        start_s=round(start + AFTER_WORD_S, 3),
                        end_s=round(end - BEFORE_WORD_S, 3),
                        word=index,
                        long=end - start >= LONG_S,
                    )
                )
        # The longest so far: words can overlap.
        spoken_until = max(spoken_until, word.end)
    return pauses


def _too_soft(words: list[Word], silences: list[Silence]) -> bool:
    ends = [silence.end for silence in silences]
    silent = 0.0
    for word in words:
        for silence in _between(silences, ends, word.start, word.end):
            silent += min(silence.end, word.end) - max(silence.start, word.start)
    return silent > TOO_SOFT * sum(word.duration for word in words)


def _between(
    silences: list[Silence], ends: list[float], start_s: float, end_s: float
) -> Iterator[Silence]:
    for index in range(bisect_right(ends, start_s), len(silences)):
        if silences[index].start >= end_s:
            return
        yield silences[index]


def of_job(job_id: str) -> list[Pause]:
    """Every pause in the video of an analysis."""
    transcript = transcript_file(job_id)
    silences = transcript.with_name("silences.json")
    try:
        changed = (transcript.stat().st_mtime_ns, silences.stat().st_mtime_ns)
    except OSError:
        return []
    return list(_load(transcript, silences, changed))


@lru_cache(maxsize=4)
def _load(transcript: Path, silences: Path, _changed: tuple[int, int]) -> tuple[Pause, ...]:
    raw = json.loads(silences.read_text(encoding="utf-8"))
    return tuple(find(Transcript.load(transcript).words, [Silence(**item) for item in raw]))


def removed_from(clip: Clip, edit: ClipEdit) -> list[Pause]:
    """The pauses that are cut out of a clip."""
    if edit.pauses == "keep":
        return []
    return [
        pause
        for pause in of_job(clip.job_id)
        if clip.start_word < pause.word <= clip.end_word
        and (pause.long or edit.pauses == "all")
        and pause.word not in edit.kept_pauses
    ]


def timeline_of(clip: Clip, edit: ClipEdit) -> Timeline:
    return Timeline(clip.start_s, clip.end_s, removed_from(clip, edit))
