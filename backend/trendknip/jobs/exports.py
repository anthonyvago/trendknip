"""Stand-in for the export queue of phase 2, so this branch works on its own.

Drop this file when merging: the real module has the same two functions.
"""

from __future__ import annotations

from ..db.models import Clip, ClipEdit, Export


class MediaMissing(RuntimeError):
    """The source file or the transcript of a clip is gone."""


def is_current(exported: Export, clip: Clip, edit: ClipEdit) -> bool:
    """Whether the export still shows the clip as it is now. Says nothing about the file."""
    return False


def render_clip(clip_id: str) -> Export:
    """Export a clip and wait for it."""
    raise MediaMissing("Exporting is not part of this branch.")
