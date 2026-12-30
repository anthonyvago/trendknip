"""Optional import of a YouTube video with yt-dlp (SPECIFICATION.md, 7.2).

This conflicts with the terms of YouTube (3.1), so it is off by default and needs
a rights choice per video. When YouTube refuses, the download ends after that one
attempt. The user can then choose a file, and everything already known stays.
"""

from __future__ import annotations

import asyncio
import errno
import logging
import os
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from .. import paths, rights
from ..db import rights_store
from ..db.models import Source
from ..pipeline import ffmpeg
from ..updates.ytdlp import library
from .base import ImportRequest, ProgressFn
from .ytdlp_engine import WorkerError, in_use, run_worker
from .ytdlp_worker import OUTPUT_NAME

log = logging.getLogger(__name__)

FILE_NAME = f"{OUTPUT_NAME}.mp4"
PARTIAL_FOLDER = ".download"

#: How often a running download looks at the cancel button.
CANCEL_CHECK_S = 0.2


class DownloadFailed(RuntimeError):
    """``code`` is a job error code from docs/API.md."""

    def __init__(self, code: str) -> None:
        super().__init__(f"The download stopped: {code}")
        self.code = code


class DownloadCancelled(RuntimeError):
    """The user cancelled the job."""


class YoutubeImporter:
    id = "youtube_ytdlp"

    def can_handle(self, request: ImportRequest) -> bool:
        return request.path is None and bool(request.source and request.source.video_id)

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        """Download the video. Cancelling this task stops it and removes partial files."""
        source = request.source
        assert source and source.video_id
        await asyncio.to_thread(rights.check_download, source)

        while not in_use.acquire(blocking=False):
            await asyncio.sleep(CANCEL_CHECK_S)
        try:
            return await _download(source, source.video_id, progress)
        finally:
            in_use.release()


async def _download(source: Source, video_id: str, progress: ProgressFn) -> Source:
    folder = paths.source_media_dir(source.id)
    partial = folder / PARTIAL_FOLDER
    shutil.rmtree(partial, ignore_errors=True)
    try:
        partial.mkdir(parents=True)
        await run_worker(
            "download",
            partial,
            library=await asyncio.to_thread(library),
            on_progress=progress,
            url=rights.video_url(video_id),
            video_id=video_id,
            large_bytes=rights.LARGE_BYTES,
            large_duration_s=rights.LARGE_DURATION_S,
            confirmed_large=rights_store.is_large_confirmed(source.id),
        )
        return _accept(source, partial / FILE_NAME, folder / FILE_NAME)
    except WorkerError as exc:
        # This text is for the log only: it can contain advice to log in.
        log.warning("yt-dlp stopped with %s: %s", exc.code, exc)
        raise DownloadFailed(exc.code) from exc
    except OSError as exc:
        full = exc.errno == errno.ENOSPC
        raise DownloadFailed("disk_full" if full else "download_failed") from exc
    finally:
        shutil.rmtree(partial, ignore_errors=True)


def _accept(source: Source, downloaded: Path, target: Path) -> Source:
    """Check the result with ffprobe before it counts as the file of the source."""
    try:
        info = ffmpeg.probe(downloaded)
    except ffmpeg.FFmpegError as exc:
        raise DownloadFailed("download_failed") from exc
    if not (info.has_video and info.has_audio and info.duration_s > 0):
        raise DownloadFailed("download_failed")
    if not rights.fits_clips(source, info.duration_s):
        raise DownloadFailed("file_mismatch")
    os.replace(downloaded, target)
    return replace(
        source,
        path=str(target),
        filename=None,
        file_state="present",
        size_bytes=target.stat().st_size,
        duration_s=info.duration_s,
        width=info.width,
        height=info.height,
        fps=info.fps,
        has_audio=True,
        has_video=True,
    )


async def download_stage(
    source: Source, *, on_progress: ProgressFn, is_cancelled: Callable[[], bool]
) -> Source:
    """First stage of every job: make sure the source has its file.

    Raises :class:`DownloadFailed`, :class:`DownloadCancelled`, or
    :class:`trendknip.rights.RightsError`. Each error has a ``code`` for the job.
    """
    # Checked again: a job can also start through a retry or after a restart.
    await asyncio.to_thread(rights.check_rights, source)
    if source.file_state == "present":
        return source

    task = asyncio.create_task(YoutubeImporter().run(ImportRequest(source=source), on_progress))
    try:
        while not (await asyncio.wait({task}, timeout=CANCEL_CHECK_S))[0]:
            if is_cancelled():
                raise DownloadCancelled("The download was cancelled.")
        updated = task.result()
    finally:
        task.cancel()
        await asyncio.wait({task})
    await asyncio.to_thread(rights_store.save_file, updated)
    return updated


def remove_partial_files() -> None:
    """Remove what a crash left behind. Only call this when nothing runs yet."""
    for folder in paths.media_dir().glob(f"*/{PARTIAL_FOLDER}"):
        shutil.rmtree(folder, ignore_errors=True)
    for file in paths.media_dir().glob("*/source.*.part"):
        file.unlink(missing_ok=True)
