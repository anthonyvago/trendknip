"""What a clip is like in an export: what could make a difference to viewers."""

from __future__ import annotations

from dataclasses import replace

from .. import generate, own_clips
from ..db.models import Clip, ClipEdit, Traits
from ..pipeline import openings, pauses, voice
from ..pipeline.branding import Branding


def of_export(clip: Clip, edit: ClipEdit, branding: Branding) -> Traits:
    opening = openings.of_clip(clip)
    timeline = pauses.timeline_of(clip, edit)
    has_intro = timeline.intro_s > 0
    # Nothing is said in a video that was made from a text, so nothing opens it either.
    silent = clip.provider == generate.PROVIDER
    question = opening.text.rstrip().rstrip("\"')\u201d\u2019").endswith("?")
    return Traits(
        opens_with_question=None if has_intro or silent else question,
        opens_well=None if has_intro or silent else not opening.warnings,
        duration_s=round(timeline.duration_s, 1),
        pauses_cut=_pauses_cut(clip, edit),
        text_on_screen=bool(branding.title),
        score=score_of(clip),
        # A comment whose moment is not in the clip is not heard.
        own_voice=bool(voice.place(timeline, edit.voice.parts)),
    )


def score_of(clip: Clip) -> int | None:
    """The score of a clip that nobody judged is always 0, which says nothing."""
    return None if clip.provider in (own_clips.PROVIDER, generate.PROVIDER) else clip.score


def _pauses_cut(clip: Clip, edit: ClipEdit) -> bool | None:
    """What happened, not what was chosen. None when there was no pause to cut."""
    only_pauses = replace(edit, cut_fillers=False)
    if pauses.removed_from(clip, only_pauses):
        return True
    every_pause = replace(only_pauses, pauses="all", kept_pauses=[])
    return False if pauses.removed_from(clip, every_pause) else None
