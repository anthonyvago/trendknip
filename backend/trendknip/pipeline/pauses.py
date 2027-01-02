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
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path
from threading import Lock

from .. import files
from ..db import store
from ..db.models import Clip, ClipEdit
from ..errors import describe
from . import ffmpeg, fillers, prepare, quiet, voice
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

#: Raise one of these when other pauses or fillers would be found. A video is then measured
#: again as long as its sound is there. Without it the saved ones stay in use: a finished
#: clip was made with them, and nobody can measure them again.
VERSION = 5
FILLERS_VERSION = 1
#: Older rules, whose pauses stay. They found much less in a real room, but clips that the
#: user already watched, approved, or exported must not become shorter by an update. Choosing
#: again in the same video uses the new rules.
SAME_PAUSES = (2, 3, 4, VERSION)

#: Speech models put the last word a little too late now and then.
ENDS_EARLIER_S = 2.0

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


def end_where_they_end(words: Sequence[Word], recording: quiet.Recording) -> list[Word]:
    """The words, without the silence that the speech model counted as theirs."""
    spans = [(word.start, word.end) for word in words]
    ends = quiet.spoken_ends(recording, spans, range(len(words)))
    return [replace(word, end=end) for word, end in zip(words, ends, strict=True)]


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
            changed = transcript.stat().st_mtime_ns
            return _load(transcript, changed, _sound_of(job_id))
    except (OSError, EOFError, wave.Error, ffmpeg.FFmpegError) as exc:
        # Without the sound nothing can be said, so everything stays.
        log.info("No pauses for job %s: %s", job_id, type(exc).__name__)
        return Found()


def _sound_of(job_id: str) -> Path | None:
    """The sound of the analysis, or the video when that came back after a clean-up."""
    audio = _audio_of(transcript_file(job_id))
    if audio.is_file():
        return audio
    job = store.get_job(job_id)
    source = store.get_source(job.source_id) if job else None
    video = Path(source.path) if source and source.file_state == "present" else None
    return video if video and video.is_file() else None


def _audio_of(transcript: Path) -> Path:
    return transcript.with_name("audio.wav")


@dataclass(frozen=True)
class _Saved:
    """What an earlier measurement left. None is what it did not look for."""

    pauses: tuple[Pause, ...]
    fillers: tuple[Filler, ...] | None
    pauses_count: bool
    fillers_count: bool


@lru_cache(maxsize=4)
def _load(file: Path, changed: int, sound: Path | None) -> Found:
    # In a file, because the sound disappears together with the video.
    saved = _read(file.with_name("pauses.json"), changed)
    if saved and saved.pauses_count and saved.fillers_count:
        return Found(saved.pauses, saved.fillers or ())

    transcript = Transcript.load(file)
    try:
        if sound is None:
            raise FileNotFoundError("The sound is gone.")
        found = _measure(transcript, sound, _audio_of(file), saved)
    except (OSError, EOFError, wave.Error, ffmpeg.FFmpegError) as exc:
        if saved is None or not _fits(saved, transcript.words):
            raise
        log.info("Using the saved pauses (%s).", type(exc).__name__)
        return Found(saved.pauses, saved.fillers or ())

    content = {
        "made_from": [VERSION, changed],
        "fillers_version": FILLERS_VERSION,
        **asdict(found),
    }
    try:
        files.write_text(file.with_name("pauses.json"), json.dumps(content))
    except OSError as exc:
        # Mostly a full disk. The result is fine, it only has to be made again.
        log.warning("The pauses could not be kept: %s", describe(exc))
    return found


def _read(file: Path, changed: int) -> _Saved | None:
    try:
        content = json.loads(file.read_text(encoding="utf-8"))
        version, made_from = content["made_from"]
        found = content.get("fillers")
        fillers_version = content.get("fillers_version", FILLERS_VERSION if version == 3 else 0)
        return _Saved(
            pauses=tuple(Pause(**item) for item in content["pauses"]),
            fillers=None if found is None else tuple(Filler(**item) for item in found),
            pauses_count=made_from == changed and version in SAME_PAUSES,
            fillers_count=made_from == changed and fillers_version == FILLERS_VERSION,
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _measure(transcript: Transcript, sound: Path, audio: Path, saved: _Saved | None) -> Found:
    """Measure what is not saved yet, or was found by other rules."""
    if sound != audio:
        prepare.extract_audio(sound, audio)
    words = transcript.words
    spans = [(word.start, word.end) for word in words]
    with quiet.Recording(audio) as recording:
        if words and recording.duration_s < words[-1].start - ENDS_EARLIER_S:
            raise EOFError("The sound stops before the words do.")
        if saved and saved.pauses_count:
            pauses = saved.pauses
        else:
            spoken = end_where_they_end(words, recording)
            pauses = tuple(
                find(spoken, lambda gaps: quiet.find(recording, spans, gaps, shortest_s=SHORT_S))
            )
        runs = fillers.candidates(words, transcript.language)
        return Found(pauses, tuple(fillers.find(words, runs, recording)))


def _fits(saved: _Saved, words: list[Word]) -> bool:
    """Whether everything lies between the words it belongs to.

    The time of the transcript can be another one, for example in a restored backup.
    """
    items: list[tuple[int, int, Cut]] = [(p.word - 1, p.word, p) for p in saved.pauses]
    items += [(f.word - 1, f.last_word + 1, f) for f in saved.fillers or ()]
    return all(
        before >= 0
        and after < len(words)
        and words[before].start <= cut.start_s
        and cut.end_s <= words[after].end
        for before, after, cut in items
    )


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
