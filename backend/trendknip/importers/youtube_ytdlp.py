"""Optional import of a video with yt-dlp, from YouTube or a pasted link (SPECIFICATION.md, 7.2).

This conflicts with the terms of YouTube (3.1), so it is off by default and needs
a rights choice per video. When YouTube refuses, the download ends after that one
attempt. The user can then choose a file, and everything already known stays.
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import logging
import os
import shutil
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from .. import disk, paths, rights
from ..db import links_store, rights_store
from ..db.models import Source
from ..errors import JobError, is_disk_full
from ..files import remove_folder

# As a module: it needs this package itself.
from ..updates import ytdlp as versions
from .base import ImportFailed, ImportRequest, ProgressFn
from .files import ACCEPTED_SUFFIXES, check_media
from .refusals import YOUTUBE
from .ytdlp_engine import WorkerError, in_use, run_worker
from .ytdlp_worker import OUTPUT_NAME

log = logging.getLogger(__name__)

PARTIAL_FOLDER = ".download"

#: How often a download looks whether an update of yt-dlp is done.
WAIT_S = 0.2


def website_of(source: Source) -> str:
    """Who has to deliver this video, for one download at a time per website.

    Only the last two parts of the name, so ``m.example.com`` and ``www.example.com`` are
    one. For a few countries that takes websites together, which only makes them slower.
    """
    if source.video_id:
        return YOUTUBE
    host = urlsplit(source.url or "").hostname or ""
    with contextlib.suppress(ValueError):
        return str(ipaddress.ip_address(host))
    return ".".join(host.rstrip(".").split(".")[-2:])


class YoutubeImport:
    id = "youtube_ytdlp"

    def can_handle(self, request: ImportRequest) -> bool:
        return request.path is None and bool(request.source and request.source.url)

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        """Download the video. Cancelling this task stops it and removes partial files."""
        source = request.source
        assert source and source.url
        # Also checked when a job is created, but a job can start again after a restart.
        await asyncio.to_thread(rights.check_download, source)

        while not in_use.join():
            await asyncio.sleep(WAIT_S)
        try:
            # The user can have turned the module off in the meantime.
            await asyncio.to_thread(rights.check_download, source)
            return await _download(source, source.url, progress)
        except JobError:
            raise
        except Exception as exc:
            full = isinstance(exc, OSError) and is_disk_full(exc)
            log.exception("The download failed unexpectedly.")
            if full:
                room = 2 * int(source.duration_s * rights.NOMINAL_BYTES_PER_S)
                space = disk.space_for(paths.media_dir(), room)
                raise ImportFailed("disk_full", type(exc).__name__, space) from exc
            raise ImportFailed("download_failed", type(exc).__name__) from exc
        finally:
            in_use.leave()


async def _download(source: Source, url: str, progress: ProgressFn) -> Source:
    folder = paths.source_media_dir(source.id)
    partial = folder / PARTIAL_FOLDER
    shutil.rmtree(partial, ignore_errors=True)
    link = links_store.find(url)
    expected = (link and link.estimated_bytes) or int(
        source.duration_s * rights.NOMINAL_BYTES_PER_S
    )
    try:
        partial.mkdir(parents=True)
        with disk.promise(partial, 2 * expected) as room:
            size = expected

            def known(real: int) -> None:
                nonlocal size
                size = real
                room.left = 2 * size

            def report(fraction: float) -> None:
                # Picture and sound exist twice while they are merged.
                room.left = int(size * (2 - fraction))
                progress(fraction)

            await run_worker(
                "download",
                partial,
                library=await asyncio.to_thread(versions.library),
                on_progress=report,
                on_size=known,
                promised_bytes=disk.promised(partial, before=room),
                url=url,
                website=source.video_id is None,
                video_id=source.video_id,
                large_bytes=rights.LARGE_BYTES,
                large_duration_s=rights.LARGE_DURATION_S,
                confirmed_large=rights_store.is_large_confirmed(source.id),
                creative_commons=rights.depends_on_website_licence(source),
            )
        return _accept(source, partial, folder)
    except WorkerError as exc:
        # Not its text, which can name the video or its maker.
        log.warning("yt-dlp stopped with %s.", exc.code)
        if exc.size:
            links_store.set_size(url, exc.size)
        space = exc.space
        if exc.code == "disk_full" and space is None:
            space = disk.space_for(folder, 2 * expected)
        raise ImportFailed(exc.code, "yt-dlp could not get the video.", space) from exc
    except TimeoutError as exc:
        raise ImportFailed("download_failed", "The website took too long.") from exc
    finally:
        # Not in a thread: a cancelled task could not wait for that.
        remove_folder(partial)


def _accept(source: Source, partial: Path, folder: Path) -> Source:
    """Check the result like a file of the user before it counts as the file of the source."""
    found = [
        file
        for file in partial.iterdir()
        if file.stem == OUTPUT_NAME and file.suffix in ACCEPTED_SUFFIXES
    ]
    if len(found) != 1:
        raise ImportFailed("download_failed", "There is no complete file.")
    try:
        info = check_media(found[0])
    except ImportFailed as exc:
        if exc.code == "unreadable_media":
            raise ImportFailed("download_failed", "The download is not readable.") from exc
        raise
    target = folder / found[0].name
    os.replace(found[0], target)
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
        has_audio=info.has_audio,
        has_video=info.has_video,
    )


def remove_partial_downloads() -> None:
    """Remove what a crash left behind. Only call this when nothing runs yet."""
    for folder in paths.media_dir().glob(f"*/{PARTIAL_FOLDER}"):
        shutil.rmtree(folder, ignore_errors=True)
