"""Stand-in for the module of phase 2 with the same name. Drop it when merging."""

from __future__ import annotations

from ..db import store
from ..db.models import Clip, ClipEdit, Job


def edit_for(clip: Clip, job: Job | None) -> ClipEdit:
    """The saved edits, or the settings the analysis ran with."""
    return store.get_clip_edit(clip.id) or ClipEdit(clip_id=clip.id)
