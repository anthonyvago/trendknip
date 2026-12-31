"""Clips that the user marks in the transcript (SPECIFICATION.md, 8.6)."""

from __future__ import annotations

from .db import store
from .db.models import Clip, Job, new_id
from .pipeline import editing
from .pipeline.captions import clean_text
from .pipeline.transcript import Transcript

#: In ``Clip.provider``. Such a clip has no score: nobody compared it with the others.
PROVIDER = "own"

TITLE_LENGTH = 60


def create(job: Job, transcript: Transcript, first: int, last: int) -> Clip:
    """Add a clip of whole words. Raises :class:`editing.BadRange`."""
    source = store.get_source(job.source_id)
    duration_s = source.duration_s if source else 0.0
    start_s, end_s = editing.range_for_words(
        transcript, first, last, duration_s=duration_s or transcript.duration
    )
    clip = Clip(
        id=new_id(),
        job_id=job.id,
        start_s=start_s,
        end_s=end_s,
        start_word=first,
        end_word=last,
        title=_title(transcript, first, last),
        provider=PROVIDER,
        found_start_s=start_s,
        found_end_s=end_s,
        found_start_word=first,
        found_end_word=last,
    )
    return store.add_clip(clip)


def _title(transcript: Transcript, first: int, last: int) -> str:
    """The first sentence, or as many whole words of it as fit."""
    words = transcript.words[first : last + 1]
    end = next((i for i, word in enumerate(words) if word.ends_sentence), len(words) - 1)
    title = ""
    for word in words[: end + 1]:
        longer = f"{title} {word.text.strip()}".strip()
        if len(longer) > TITLE_LENGTH:
            break
        title = longer
    # One endless word, for example in a language without spaces.
    return clean_text((title or words[0].text.strip()[:TITLE_LENGTH]).rstrip(" .,;:")) or "Clip"
