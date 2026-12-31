"""A file the user chooses for a video that is already known.

For example a video from the feed that cannot be downloaded. The title, channel, link,
and rights of the source stay; only the file is new.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..db.models import Source
from ..jobs.previews import previews
from ..threads import imports, run_in
from .base import ImportRequest, ProgressFn
from .files import store_media


class LinkedFile:
    id = "linked_file"

    def can_handle(self, request: ImportRequest) -> bool:
        return request.path is not None and request.source is not None

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        assert request.path is not None
        assert request.source is not None
        return await run_in(imports, self._run, request.path, request.source, request, progress)

    def _run(
        self, path: Path, source: Source, request: ImportRequest, progress: ProgressFn
    ) -> Source:
        previews.discard(source.id)
        info = store_media(path, source.id, owned=request.owned, progress=progress)
        return replace(
            source,
            path=str(info.path),
            filename=request.filename or path.name,
            duration_s=info.duration_s,
            width=info.width,
            height=info.height,
            fps=info.fps,
            has_audio=info.has_audio,
            has_video=info.has_video,
            size_bytes=info.path.stat().st_size,
            file_state="present",
        )
