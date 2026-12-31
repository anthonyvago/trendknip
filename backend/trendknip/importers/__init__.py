"""Ways to get a video into the app (SPECIFICATION.md, 7.1).

Every way is an importer behind the same interface, so one that breaks or disappears
does not stop the rest of the app.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import replace
from pathlib import Path

from .. import paths
from ..db import reset_connections, rights_store, store
from ..db.models import Source, utcnow
from ..errors import describe
from ..jobs.previews import PREVIEW_NAME, THUMBNAIL_NAME, make_thumbnail, previews
from ..pipeline import pauses
from ..threads import imports, run_in
from .base import ImportFailed, ImportRequest, ProgressFn, SourceImporter
from .linked_file import LinkedFile
from .local_file import LocalFile
from .youtube_ytdlp import YoutubeImport, website_of

__all__ = [
    "IMPORTERS",
    "ImportFailed",
    "ImportRequest",
    "ProgressFn",
    "SourceImporter",
    "run_import",
    "website_of",
]

log = logging.getLogger(__name__)

#: The first importer that can handle a request gets it.
IMPORTERS: list[SourceImporter] = [LinkedFile(), LocalFile(), YoutubeImport()]

#: Clips point at moments in the video, so a new file has to be the same video.
SAME_LENGTH_S = 2.0


async def run_import(request: ImportRequest, progress: ProgressFn = lambda _: None) -> Source:
    """Import a video, save the source, and prepare what the interface shows of it."""
    importer = next((i for i in IMPORTERS if i.can_handle(request)), None)
    if importer is None:
        raise ImportFailed("unsupported_format", "Nothing can import this.")
    source = await importer.run(request, progress)
    source = replace(source, file_changed_at=utcnow())
    await run_in(imports, _finish, source, request.source)
    return source


def _finish(source: Source, before: Source | None) -> None:
    if before is None:
        store.create_source(source)
    else:
        same_length = abs(source.duration_s - before.duration_s) <= SAME_LENGTH_S
        if not same_length and rights_store.has_clips(source.id):
            Path(source.path).unlink(missing_ok=True)
            raise ImportFailed("file_mismatch", "The clips belong to a video of another length.")
        store.update_source(source, store.FILE_COLUMNS)
        # Made from the earlier file.
        for name in (PREVIEW_NAME, THUMBNAIL_NAME):
            (paths.source_media_dir(source.id) / name).unlink(missing_ok=True)
    make_thumbnail(source)
    previews.get(source)
    if before is not None and rights_store.has_clips(source.id):
        # The clips need the sound again. Made now, the project opens without a wait.
        threading.Thread(
            target=_measure_pauses, args=(source.id,), name="sound", daemon=True
        ).start()


def _measure_pauses(source_id: str) -> None:
    try:
        for job in store.list_jobs_for_source(source_id):
            if job.status == "done":
                pauses.of_job(job.id)
    except Exception as exc:  # Opening the project tries again, and says what is wrong.
        log.warning("The sound of a returned video was not measured (%s).", describe(exc))
    finally:
        reset_connections()
