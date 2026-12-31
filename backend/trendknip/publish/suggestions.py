"""Suggests the texts of a post from what is known about the clip."""

from __future__ import annotations

from ..db.models import Clip
from .texts import Suggestion, suggest
from .validation import attribution_for, rights_of


def for_clip(clip: Clip, provider: str) -> Suggestion:
    return suggest(
        provider,
        title=clip.title,
        # Clips from before version 0.1.1 have no description.
        description=clip.description or clip.hook,
        hashtags=clip.hashtags,
        attribution=attribution_for(rights_of(clip), provider),
    )
