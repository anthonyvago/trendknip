"""Clean-up of source files and YouTube details (SPECIFICATION.md, 6.3 and 7.2)."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import config, paths
from .db import rights_store, store
from .db.models import Source, utcnow
from .jobs.exports import exports
from .jobs.previews import PREVIEW_NAME, previews

log = logging.getLogger(__name__)

#: How long a choice of rights waits for an analysis that did not start.
UNUSED_CHOICE = timedelta(days=1)


def clean_up(now: datetime | None = None) -> None:
    """Remove what no longer may or needs to be kept."""
    now = now or datetime.now(UTC)
    rights_store.delete_never_started((now - UNUSED_CHOICE).isoformat(timespec="seconds"))
    rights_store.follow_feed()
    days = config.load().imports.delete_sources_after_days
    if days is None:
        return
    limit = now - timedelta(days=days)
    for source in rights_store.list_unused_since(limit.isoformat(timespec="seconds")):
        if not exports.is_busy_with(source.id):
            _remove_file(source)


def _remove_file(source: Source) -> None:
    """Remove the media. Clips, transcript, thumbnail, and exports stay."""
    path = Path(source.path)
    if not paths.is_inside(path, paths.source_media_dir(source.id)):
        return
    previews.discard(source.id)
    sounds = [paths.job_work_dir(j.id) / "audio.wav" for j in store.list_jobs_for_source(source.id)]
    try:
        # The source comes last. If a copy is in use, everything is tried again next time.
        for item in (*sounds, path.with_name(PREVIEW_NAME), path):
            item.unlink(missing_ok=True)
    except OSError as exc:  # A player can keep the file in use on Windows.
        log.warning("Source %s could not be removed yet: %s", source.id, type(exc).__name__)
        return
    store.update_source(
        replace(source, file_state="removed", size_bytes=0, file_changed_at=utcnow())
    )
