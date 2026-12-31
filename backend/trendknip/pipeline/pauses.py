"""Pauses in the speech that can be taken out of a clip (SPECIFICATION.md, 8.4).

A pause only counts where two things agree: no word is spoken, and nothing else is heard.
A gap between words can hold laughter or music, and a silence can be the quiet part of a
word.
"""

from __future__ import annotations

import json
import logging
import wave
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock

from .. import files
from ..db.models import Clip, ClipEdit
from . import quiet, voice
from .editing import transcript_file
from .timeline import Cut, Timeline
from .transcript import Transcript, Word

log = logging.getLogger(__name__)

#: How long a silence has to be, in seconds.
SHORT_S = 0.5
LONG_S = 1.0

#: What stays of it after the last word and before the next one: a normal breath.
AFTER_WORD_S = 0.18
BEFORE_WORD_S = 0.12

#: Raise this when other pauses would be found, so that every video is measured again.
VERSION = 2

#: Gives the quiet stretches in each of these gaps.
Listen = Callable[[Sequence[quiet.Span]], list[list[quiet.Span]]]

_measuring = Lock()


@dataclass(frozen=True)
class Pause(Cut):
    """The part that disappears. The breath around it is already left out."""

    #: Index of the word after the pause. One gap between words can hold two pauses, for
    #: example with a cough in between; they belong together.
    word: int
    long: bool


def find(words: list[Word], listen: Listen) -> list[Pause]:
    gaps: list[tuple[int, quiet.Span]] = []
    spoken_until = words[0].end if words else 0.0
    for index, word in enumerate(words[1:], start=1):
        if round(word.start - spoken_until, 6) >= SHORT_S:
            gaps.append((index, (spoken_until, word.start)))
        # The longest so far: words can overlap.
        spoken_until = max(spoken_until, word.end)

    stretches = listen([gap for _, gap in gaps])
    return [
        Pause(
            start_s=round(start + AFTER_WORD_S, 3),
            end_s=round(end - BEFORE_WORD_S, 3),
            word=index,
            long=round(end - start, 6) >= LONG_S,
        )
        for (index, _), found in zip(gaps, stretches, strict=True)
        for start, end in found
    ]


def of_job(job_id: str) -> list[Pause]:
    """Every pause in the video of an analysis.

    Measured when somebody first asks, so it also works for older analyses.
    """
    transcript = transcript_file(job_id)
    try:
        # One at a time: the interface asks for several clips at once.
        with _measuring:
            return list(_load(transcript, transcript.stat().st_mtime_ns))
    except (OSError, EOFError, wave.Error) as exc:
        # Without the sound nothing can be said, so everything stays.
        log.info("No pauses for job %s: %s", job_id, type(exc).__name__)
        return []


@lru_cache(maxsize=4)
def _load(transcript: Path, changed: int) -> tuple[Pause, ...]:
    # In a file, because the sound disappears together with the video.
    saved = transcript.with_name("pauses.json")
    made_from = [VERSION, changed]
    try:
        content = json.loads(saved.read_text(encoding="utf-8"))
        if content["made_from"] == made_from:
            return tuple(Pause(**item) for item in content["pauses"])
    except (OSError, ValueError, KeyError, TypeError):
        pass

    words = Transcript.load(transcript).words
    spans = [(word.start, word.end) for word in words]
    with quiet.Recording(transcript.with_name("audio.wav")) as recording:
        found = find(words, lambda gaps: quiet.find(recording, spans, gaps, shortest_s=SHORT_S))
    content = {"made_from": made_from, "pauses": [asdict(pause) for pause in found]}
    files.write_text(saved, json.dumps(content))
    return tuple(found)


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
    intro_s = voice.intro_length(edit.voice.parts)
    return Timeline(clip.start_s, clip.end_s, removed_from(clip, edit), intro_s)
