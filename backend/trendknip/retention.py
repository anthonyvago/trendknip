"""Clean-up of source files and YouTube details (SPECIFICATION.md, 6.3 and 7.2)."""

from __future__ import annotations

import logging
from collections.abc import Collection
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import config, paths
from .db import rights_store
from .db.models import Source

log = logging.getLogger(__name__)


def clean_up(*, exporting: Collection[str] = (), now: datetime | None = None) -> None:
    """Remove what no longer may or needs to be kept.

    ``exporting`` holds the ids of sources with a running export.
    """
    rights_store.follow_feed()
    days = config.load().imports.delete_sources_after_days
    if days is None:
        return
    limit = (now or datetime.now(UTC)) - timedelta(days=days)
    for source in rights_store.list_unused_since(limit.isoformat(timespec="seconds")):
        if source.id not in exporting:
            _remove_file(source)


def _remove_file(source: Source) -> None:
    """Remove the media. Clips, transcript, thumbnails, and exports stay."""
    path = Path(source.path)
    if not paths.is_inside(path, paths.source_media_dir(source.id)):
        return
    # The source comes last. If a copy is in use, everything is tried again next time.
    copies = [
        paths.job_work_dir(job_id) / "audio.wav" for job_id in rights_store.list_job_ids(source.id)
    ]
    try:
        for item in (*copies, path):
            item.unlink(missing_ok=True)
    except OSError as exc:  # A player can keep the file in use on Windows.
        log.warning("Source %s could not be removed yet: %s", source.id, type(exc).__name__)
        return
    rights_store.save_file(replace(source, file_state="removed", size_bytes=0))
