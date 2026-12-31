"""Pauses in the speech that can be taken out of a clip (SPECIFICATION.md, 8.4), and what
is cut out of a clip altogether: pauses and filler words.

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
from . import fillers, quiet, voice
from .editing import caption_words, transcript_file
from .fillers import Filler
from .timeline import Cut, Timeline
from .transcript import Transcript, Word

log = logging.getLogger(__name__)

#: How long a silence has to be, in seconds.
SHORT_S = 0.5
LONG_S = 1.0

#: Two cuts with less than this in between are one: too short for a word, and for a fade.
APART_S = 0.05

#: What stays of it after the last word and before the next one: a normal breath.
AFTER_WORD_S = 0.18
BEFORE_WORD_S = 0.12

#: Raise this when other pauses would be found, so that every video is measured again.
VERSION = 3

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


@dataclass(frozen=True)
class Found:
    """Everything in the video of one analysis that can be cut out."""

    pauses: tuple[Pause, ...] = ()
    fillers: tuple[Filler, ...] = ()


def of_job(job_id: str) -> Found:
    """Measured when somebody first asks, so it also works for older analyses."""
    transcript = transcript_file(job_id)
    try:
        # One at a time: the interface asks for several clips at once.
        with _measuring:
            return _load(transcript, transcript.stat().st_mtime_ns)
    except (OSError, EOFError, wave.Error) as exc:
        # Without the sound nothing can be said, so everything stays.
        log.info("No pauses for job %s: %s", job_id, type(exc).__name__)
        return Found()


@lru_cache(maxsize=4)
def _load(file: Path, changed: int) -> Found:
    # In a file, because the sound disappears together with the video.
    saved = file.with_name("pauses.json")
    made_from = [VERSION, changed]
    try:
        content = json.loads(saved.read_text(encoding="utf-8"))
        if content["made_from"] == made_from:
            return Found(
                tuple(Pause(**item) for item in content["pauses"]),
                tuple(Filler(**item) for item in content["fillers"]),
            )
    except (OSError, ValueError, KeyError, TypeError):
        pass

    transcript = Transcript.load(file)
    words = transcript.words
    spans = [(word.start, word.end) for word in words]
    with quiet.Recording(file.with_name("audio.wav")) as recording:
        found = Found(
            tuple(find(words, lambda gaps: quiet.find(recording, spans, gaps, shortest_s=SHORT_S))),
            tuple(fillers.find(words, fillers.candidates(words, transcript.language), recording)),
        )
    files.write_text(saved, json.dumps({"made_from": made_from, **asdict(found)}))
    return found


def removed_from(clip: Clip, edit: ClipEdit) -> list[Cut]:
    """What is cut out of a clip, in order and apart from each other."""
    pauses = [
        pause
        for pause in (of_job(clip.job_id).pauses if edit.pauses != "keep" else ())
        if clip.start_word < pause.word <= clip.end_word
        and (pause.long or edit.pauses == "all")
        and pause.word not in edit.kept_pauses
    ]
    return joined([*pauses, *removed_fillers(clip, edit)])


def removed_fillers(clip: Clip, edit: ClipEdit) -> list[Filler]:
    if not edit.cut_fillers:
        return []
    return [
        filler
        for filler in of_job(clip.job_id).fillers
        if clip.start_word < filler.word
        and filler.last_word < clip.end_word
        and filler.word not in edit.kept_fillers
    ]


def joined(cuts: Sequence[Cut]) -> list[Cut]:
    """A filler word takes the silence around it along, so it can overlap with a pause."""
    result: list[Cut] = []
    for cut in sorted(cuts, key=lambda cut: cut.start_s):
        if result and cut.start_s < result[-1].end_s + APART_S:
            result[-1] = Cut(result[-1].start_s, max(result[-1].end_s, cut.end_s))
        else:
            result.append(Cut(cut.start_s, cut.end_s))
    return result


def timeline_of(clip: Clip, edit: ClipEdit) -> Timeline:
    intro_s = voice.intro_length(edit.voice.parts)
    return Timeline(clip.start_s, clip.end_s, removed_from(clip, edit), intro_s)


def words_of(transcript: Transcript, clip: Clip, edit: ClipEdit) -> list[Word]:
    """The words of the captions: corrected, and without the filler words that are cut out."""
    gone = {
        index
        for filler in removed_fillers(clip, edit)
        for index in range(filler.word, filler.last_word + 1)
    }
    return caption_words(transcript, clip, edit.word_edits | dict.fromkeys(gone, ""))
