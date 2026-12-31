"""Sources: importing videos, attaching subtitles, and removing them."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, Request

from .. import disk, paths, recordings
from ..db import publish_store, rights_store, store
from ..db.models import Source, utcnow
from ..db.publish_store import Publication
from ..errors import is_disk_full
from ..importers import ImportFailed, ImportRequest, run_import
from ..importers.files import check_space, check_suffix, staging_folder
from ..importers.subtitles import BadSubtitles, store_subtitles
from ..jobs.exports import exports
from ..jobs.previews import previews
from .claims import claim_source
from .errors import api_error, disk_full
from .publish import PublicationOut
from .schemas import PathIn, SourceOut
from .uploads import receive_file

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sources", tags=["sources"])

IMPORT_STATUS = {"unsupported_format": 415}


def import_error(exc: ImportFailed) -> Exception:
    if exc.code == "disk_full":
        return disk_full(exc.space)
    return api_error(IMPORT_STATUS.get(exc.code, 422), exc.code, str(exc))


async def _get(source_id: str) -> Source:
    source = await asyncio.to_thread(store.get_source, source_id)
    if source is None:
        raise api_error(404, "not_found", "There is no such source.")
    return source


@router.get("")
async def list_sources() -> list[SourceOut]:
    def read() -> list[SourceOut]:
        rights = rights_store.get_all()
        return [SourceOut.with_rights(s, rights.get(s.id)) for s in store.list_sources()]

    return await asyncio.to_thread(read)


@router.get("/{source_id}")
async def get_source(source_id: str) -> SourceOut:
    return SourceOut.of(await _get(source_id))


@router.post("/import", status_code=201)
async def import_file(payload: PathIn) -> SourceOut:
    """Copy a file the user chose in the system dialog."""
    try:
        return SourceOut.of(await run_import(ImportRequest(path=Path(payload.path))))
    except ImportFailed as exc:
        raise import_error(exc) from exc


@router.post("/upload", status_code=201)
async def upload_file(request: Request) -> SourceOut:
    """The same for a file that arrives as form data."""
    size = request.headers.get("content-length", "")
    expected = int(size) if size.isdigit() else 0
    try:
        with staging_folder() as staging:
            check_space(staging, expected)
            received = staging / "upload"
            filename = await receive_file(request, received)
            # The importer goes by the suffix; the rest of the name is only for show.
            name = filename.replace("\\", "/").rsplit("/", 1)[-1]
            path = received.rename(staging / f"upload{check_suffix(name)}")
            return SourceOut.of(
                await run_import(ImportRequest(path=path, owned=True, filename=name))
            )
    except ImportFailed as exc:
        raise import_error(exc) from exc
    except OSError as exc:
        if is_disk_full(exc):
            raise disk_full(disk.space_for(paths.media_dir(), expected)) from exc
        raise


@router.post("/{source_id}/subtitles")
async def attach_subtitles(source_id: str, payload: PathIn) -> SourceOut:
    """Attach an .srt, which the analysis uses instead of transcribing."""
    source = await _get(source_id)
    try:
        stored = await asyncio.to_thread(store_subtitles, Path(payload.path), source.id)
    except BadSubtitles as exc:
        raise api_error(422, "bad_subtitles", str(exc)) from exc
    updated = replace(source, subtitles_path=str(stored))
    return SourceOut.of(await asyncio.to_thread(store.update_source, updated, ("subtitles_path",)))


@router.get("/{source_id}/posts")
async def waiting_posts(source_id: str) -> list[PublicationOut]:
    """Posts with clips of this source that still wait in Postiz.

    They are not removed together with the source, so the user should know about them.
    """
    source = await _get(source_id)

    def read() -> list[PublicationOut]:
        posts = publish_store.list_for_source(source.id)
        return [PublicationOut.of(post) for post in posts if _is_waiting(post)]

    return await asyncio.to_thread(read)


def _is_waiting(post: Publication) -> bool:
    if post.status != "scheduled":
        return post.status == "draft" or post.sending
    # Without news from Postiz a post keeps this status after its moment.
    return post.scheduled_at is not None and post.scheduled_at > utcnow()


@router.delete("/{source_id}", status_code=204)
async def delete_source(source_id: str) -> None:
    """Remove a source with everything made from it, except exported files."""
    source = await _get(source_id)
    with claim_source(source_id):
        await asyncio.to_thread(_delete, source)


def _delete(source: Source) -> None:
    jobs = store.list_jobs_for_source(source.id)
    if any(job.status in ("queued", "running") for job in jobs) or exports.is_busy_with(source.id):
        raise api_error(409, "busy", "This video is still being worked on.")
    previews.discard(source.id)
    # A recording that is being written down finds out that its project is gone.
    with recordings.changing:
        store.delete_source(source.id)
    for folder in (
        paths.source_media_dir(source.id),
        *(paths.job_work_dir(job.id) for job in jobs),
    ):
        _remove(folder)


def _remove(folder: Path) -> None:
    """Remove a folder. Windows refuses while the player still has a file open."""
    for _ in range(10):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.2)
    log.warning("Could not remove %s completely.", folder.name)
