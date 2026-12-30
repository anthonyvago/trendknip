"""Collects what is known about a clip and suggests texts for it."""

from __future__ import annotations

from pathlib import Path

from ..db import store
from ..db.models import Clip
from ..pipeline.transcript import Transcript
from .texts import Suggestion, suggest
from .validation import needs_attribution, rights_of


def for_clip(clip: Clip, provider: str) -> Suggestion:
    rights = rights_of(clip)
    text, language = _transcript(clip)
    return suggest(
        provider,
        title=clip.title,
        hook=clip.hook,
        transcript=text,
        language=language,
        attribution=rights.attribution if rights and needs_attribution(rights) else "",
    )


def _transcript(clip: Clip) -> tuple[str, str]:
    """The words of the clip, with the corrections of the user, and the language."""
    row = store.get_transcript(clip.job_id)
    if row is None or not Path(row.json_path).is_file():
        return "", ""
    transcript = Transcript.load(Path(row.json_path))
    edit = store.get_clip_edit(clip.id)
    corrections = edit.word_edits if edit else {}
    words = transcript.slice(clip.start_word, clip.end_word)
    text = " ".join(
        corrections.get(index, word.text) for index, word in enumerate(words, clip.start_word)
    )
    return text, row.language or transcript.language
