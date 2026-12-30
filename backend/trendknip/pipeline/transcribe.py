"""Transcribe stage — audio, or a subtitle file, to words with times."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path

import pysubs2

from .. import models
from ..config import WhisperSettings
from ..errors import JobError
from .engines import TranscriptionEngine
from .engines.faster_whisper import FasterWhisperEngine
from .transcript import Segment, Transcript, Word

log = logging.getLogger(__name__)

#: Share of the stage's progress bar for fetching the speech model.
DOWNLOAD_SHARE = 0.3

#: Progress detail while the speech model is being fetched (docs/API.md).
MODEL_DOWNLOAD = "model_download"

#: Reports a 0..1 fraction and what is going on, if that needs explaining.
ProgressFn = Callable[[float, str | None], None]


def transcribe(
    audio: Path,
    settings: WhisperSettings,
    *,
    on_progress: ProgressFn,
    cancelled: Callable[[], bool],
    engine: TranscriptionEngine | None = None,
) -> Transcript:
    """Transcribe a 16 kHz mono file, downloading the speech model if needed."""
    if settings.model not in {spec.id for spec in models.SPEECH_MODELS}:
        raise JobError("model_missing", f"There is no speech model called {settings.model!r}.")

    share = 0.0 if models.is_installed(settings.model) else DOWNLOAD_SHARE
    model = models.ensure(
        settings.model,
        on_progress=lambda fraction: on_progress(share * fraction, MODEL_DOWNLOAD),
        cancelled=cancelled,
    )

    on_progress(share, None)
    transcript = (engine or FasterWhisperEngine()).transcribe(
        audio,
        model,
        settings,
        on_progress=lambda fraction: on_progress(share + (1 - share) * fraction, None),
        cancelled=cancelled,
    )
    if not transcript.words:
        raise JobError("no_speech", "No speech was detected in this audio.")

    _order_times(transcript.words)
    log.info("Transcribed %d words.", len(transcript.words))
    return transcript


def _order_times(words: list[Word]) -> None:
    """Make times never run backwards; lookups search the start times by bisection."""
    previous = 0.0
    for word in words:
        word.start = max(word.start, previous)
        word.end = max(word.end, word.start)
        previous = word.start


# --------------------------------------------------------------------------
# Subtitles
# --------------------------------------------------------------------------

_TAGS = re.compile(r"<[^>]*>")
#: Sound descriptions such as "[music]", which nobody says.
_DESCRIPTIONS = re.compile(r"\[[^\]]*\]|[♪♫]")
#: "- " and ">> " mark a change of speaker.
_SPEAKER_MARKS = re.compile(r"^\s*(?:-|>>)\s*", re.MULTILINE)


def load_subtitles(path: Path, *, duration_s: float | None = None) -> Transcript:
    """Read an ``.srt`` file, spreading the words of each line over its time.

    Longer words get more time. That is less precise than measured times, but
    close enough for captions.
    """
    transcript = Transcript(source="subtitles")
    cues = sorted(_read_subtitles(path), key=lambda cue: cue.start)
    for index, cue in enumerate(cues):
        start = cue.start / 1000
        end = cue.end / 1000
        if index + 1 < len(cues):
            end = min(end, cues[index + 1].start / 1000)
        if duration_s:
            end = min(end, duration_s)
        texts = _plain_text(cue).split()
        if not texts or end <= start:
            continue

        first_word = len(transcript.words)
        transcript.words += _spread(texts, start, end)
        transcript.segments.append(
            Segment(
                text=" ".join(texts),
                start=start,
                end=end,
                first_word=first_word,
                last_word=len(transcript.words) - 1,
            )
        )

    if not transcript.words:
        raise JobError("bad_subtitles", "The subtitle file has no text within this video.")
    return transcript


def _read_subtitles(path: Path) -> list[pysubs2.SSAEvent]:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise JobError("bad_subtitles", "The subtitle file cannot be opened.") from exc
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Older subtitle tools on Windows write the Western European code page.
        text = data.decode("cp1252", errors="replace")
    try:
        return pysubs2.SSAFile.from_string(text, format_="srt").events
    except Exception as exc:
        raise JobError("bad_subtitles", "The subtitle file is not a valid SRT file.") from exc


def _plain_text(cue: pysubs2.SSAEvent) -> str:
    text = _DESCRIPTIONS.sub(" ", _TAGS.sub("", cue.plaintext))
    return _SPEAKER_MARKS.sub("", text)


def _spread(texts: list[str], start: float, end: float) -> list[Word]:
    total = sum(len(text) for text in texts)
    words: list[Word] = []
    position = 0
    for text in texts:
        word_start = start + (end - start) * position / total
        position += len(text)
        words.append(Word(text, word_start, start + (end - start) * position / total))
    return words
