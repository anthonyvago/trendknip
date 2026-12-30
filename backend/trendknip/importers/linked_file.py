"""Attach a chosen file to a source that has none yet."""

from __future__ import annotations

import asyncio
import contextlib
import errno
import os
import shutil
from dataclasses import replace
from pathlib import Path

from .. import paths
from ..db.models import Source
from ..pipeline import ffmpeg, ingest
from .base import ImportFailed, ImportRequest, ProgressFn


class LinkedFileImporter:
    id = "linked_file"

    def can_handle(self, request: ImportRequest) -> bool:
        return request.path is not None and request.source is not None

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        assert request.path and request.source
        source = await asyncio.to_thread(_attach, request.path, request.source)
        progress(1.0)
        return source


def _attach(path: Path, source: Source) -> Source:
    if path.suffix.lower() not in ingest.ACCEPTED_SUFFIXES:
        raise ImportFailed("unsupported_format", "This kind of file is not supported.")
    try:
        info = ffmpeg.probe(path)
    except ffmpeg.FFmpegError as exc:
        raise ImportFailed("unreadable_media", "The file is not readable as media.") from exc
    if not info.has_audio:
        raise ImportFailed("no_audio", "The file has no sound.")

    folder = paths.source_media_dir(source.id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"source{path.suffix.lower()}"
    partial = target.with_name(target.name + ".part")
    try:
        shutil.copyfile(path, partial)
        os.replace(partial, target)
    except OSError as exc:
        with contextlib.suppress(OSError):
            partial.unlink()
        code = "disk_full" if exc.errno == errno.ENOSPC else "unreadable_media"
        raise ImportFailed(code, "The file could not be copied.") from exc
    return replace(
        source,
        path=str(target),
        filename=path.name,
        file_state="present",
        size_bytes=target.stat().st_size,
        duration_s=info.duration_s,
        width=info.width,
        height=info.height,
        fps=info.fps,
        has_audio=info.has_audio,
        has_video=info.has_video,
    )
