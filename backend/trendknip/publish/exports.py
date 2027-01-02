"""The video file that belongs to a clip."""

from __future__ import annotations

from pathlib import Path

from ..db import store
from ..db.models import Clip, Export
from ..jobs import exports as export_jobs
from ..pipeline import editing
from .errors import PublishError


def current(clip: Clip) -> Export | None:
    """The newest export that shows the clip as it is now."""
    for export in store.list_exports(clip.id):
        if is_intact(export) and is_current(export, clip):
            return export
    return None


def is_intact(export: Export) -> bool:
    """Whether the file is still the one that was exported."""
    path = Path(export.path)
    return path.is_file() and path.stat().st_size == export.size_bytes


def is_current(export: Export, clip: Clip, look: export_jobs.Look | None = None) -> bool:
    edit = editing.edit_for(clip, store.get_job(clip.job_id))
    return export_jobs.is_current(export, clip, edit, look)


def can_render(clip: Clip) -> bool:
    job = store.get_job(clip.job_id)
    source = store.get_source(job.source_id) if job else None
    return source is not None and Path(source.path).is_file()


def ensure(clip_id: str, export_id: str) -> Export:
    """The export chosen when publishing. Without one, the clip is exported first."""
    if export_id:
        chosen = store.get_export(export_id)
        if chosen is None or not is_intact(chosen):
            raise PublishError("export_changed", "The exported video is gone or was changed.")
        return chosen

    clip = store.get_clip(clip_id)
    if clip is None:
        raise PublishError("not_exported", "The clip no longer exists.")
    export = current(clip)
    if export is not None:
        return export
    try:
        return export_jobs.render_clip(clip_id)
    except RuntimeError as exc:
        # A missing source, a failed render, or an export the user cancelled.
        code = getattr(exc, "code", "not_exported")
        raise PublishError(code, "The clip could not be exported.") from exc
