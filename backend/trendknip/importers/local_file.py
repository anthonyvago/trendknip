"""A file the user drops or chooses."""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import paths
from ..db.models import Source, new_id
from ..pipeline.captions import clean_text
from ..threads import imports, run_in
from .base import ImportRequest, ProgressFn
from .files import store_media

MAX_TITLE = 200


class LocalFile:
    id = "local_file"

    def can_handle(self, request: ImportRequest) -> bool:
        return request.path is not None and request.source is None

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        assert request.path is not None
        return await run_in(imports, self._run, request.path, request, progress)

    def _run(self, path: Path, request: ImportRequest, progress: ProgressFn) -> Source:
        source_id = new_id()
        try:
            info = store_media(path, source_id, owned=request.owned, progress=progress)
        except Exception:
            shutil.rmtree(paths.source_media_dir(source_id), ignore_errors=True)
            raise
        filename = request.filename or path.name
        return Source(
            id=source_id,
            type="upload",
            path=str(info.path),
            filename=filename,
            title=clean_text(Path(filename).stem)[:MAX_TITLE],
            duration_s=info.duration_s,
            width=info.width,
            height=info.height,
            fps=info.fps,
            has_audio=info.has_audio,
            has_video=info.has_video,
            size_bytes=info.path.stat().st_size,
        )
