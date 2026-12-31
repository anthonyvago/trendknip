"""What the user changed about a clip, applied to the transcript."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

from .. import paths
from ..db import store
from ..db.models import Clip, ClipEdit, Job
from .captions import clean_text
from .transcript import Transcript, Word

#: Room before the first and after the last word, so no sound is cut off. Never into
#: the words next to them.
PADDING_S = 0.12


#: Held while a clip is read, changed, and written. The interface saves while the user
#: works, and an export can finish at any moment.
lock = threading.Lock()


class BadRange(ValueError):
    """The requested range does not contain a word."""


def transcript_file(job_id: str) -> Path:
    return paths.job_work_dir(job_id) / "transcript.json"


def edit_for(clip: Clip, job: Job | None) -> ClipEdit:
    """The saved edits, or the settings the analysis ran with."""
    saved = store.get_clip_edit(clip.id)
    if saved is not None:
        return saved
    export = job.settings.get("export", {}) if job else {}
    return ClipEdit(
        clip_id=clip.id,
        **{key: export[key] for key in ("caption_style", "ratio", "pauses") if key in export},
    )


def range_for_words(
    transcript: Transcript, first: int, last: int, *, duration_s: float
) -> tuple[float, float]:
    """Start and end in seconds of a clip from word ``first`` up to and including ``last``."""
    words = transcript.words
    if not 0 <= first <= last < len(words):
        raise BadRange(f"No words {first} to {last} in a transcript of {len(words)}.")
    before = words[first - 1].end if first > 0 else 0.0
    after = words[last + 1].start if last + 1 < len(words) else duration_s
    start_s = min(words[first].start, max(before, words[first].start - PADDING_S))
    end_s = max(words[last].end, min(after, words[last].end + PADDING_S))
    if end_s <= start_s:
        raise BadRange("The range has no length.")
    return start_s, end_s


def words_for_range(transcript: Transcript, start_s: float, end_s: float) -> tuple[int, int]:
    """The words whose edges are closest to the given times."""
    words = transcript.words
    if not words or end_s <= start_s:
        raise BadRange("The range has no words.")
    first = min(range(len(words)), key=lambda i: abs(words[i].start - start_s))
    last = min(range(len(words)), key=lambda i: abs(words[i].end - end_s))
    return first, max(first, last)


def clean_word_edits(edits: dict[int, str], words: list[Word]) -> dict[int, str]:
    """Keep only the edits that change a word. An empty text leaves the word out."""
    cleaned: dict[int, str] = {}
    for index, text in edits.items():
        if not 0 <= index < len(words):
            raise BadRange(f"There is no word {index}.")
        text = clean_text(text)
        if text != words[index].text.strip():
            cleaned[index] = text
    return cleaned


def clean_kept_pauses(kept: list[int], transcript: Transcript) -> list[int]:
    if any(not 0 < index < len(transcript.words) for index in kept):
        raise BadRange("There is no pause before one of these words.")
    return sorted(set(kept))


def corrected(words: list[Word], edits: dict[int, str]) -> list[Word]:
    """The words to show of a recording of the user, with their corrections."""
    found = [replace(word, text=edits.get(i, word.text)) for i, word in enumerate(words)]
    return [word for word in found if word.text.strip()]


def clean_kept_fillers(kept: list[int], transcript: Transcript) -> list[int]:
    if any(not 0 <= index < len(transcript.words) for index in kept):
        raise BadRange("There is no such word.")
    return sorted(set(kept))


def caption_words(transcript: Transcript, clip: Clip, edits: dict[int, str]) -> list[Word]:
    """The words to show, with the corrections of the user."""
    words = [
        replace(word, text=edits.get(index, word.text))
        for index, word in enumerate(transcript.words)
        if clip.start_word <= index <= clip.end_word
    ]
    return [word for word in words if word.text.strip()]
