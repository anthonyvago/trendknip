"""The video file that belongs to a clip."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ..db import store
from ..db.models import Export
from .errors import PublishError

#: Renders a clip and returns the finished export. The part that owns the export
#: tasks sets this. While it is None, a clip has to be exported before publishing.
render: Callable[[str], Export] | None = None


def current(clip_id: str) -> Export | None:
    """The newest export that still exists and was made after the last edit."""
    edit = store.get_clip_edit(clip_id)
    for export in store.list_exports(clip_id):
        if edit is not None and export.created_at < edit.updated_at:
            return None
        if Path(export.path).is_file():
            return export
    return None


def ensure(clip_id: str, export_id: str) -> Export:
    """The export chosen when publishing, or else a current one, rendered if needed."""
    chosen = store.get_export(export_id)
    if chosen is not None and Path(chosen.path).is_file():
        return chosen
    export = current(clip_id)
    if export is None and render is not None and store.get_clip(clip_id) is not None:
        export = render(clip_id)
    if export is None:
        raise PublishError("not_exported", "The exported video no longer exists.")
    return export
