"""Ways to get a video into the app (SPECIFICATION.md, 7.1).

Every way is an importer behind the same interface, so one that breaks or disappears
does not stop the rest of the app.
"""

from __future__ import annotations

from ..db import store
from ..db.models import Source
from ..jobs.previews import make_thumbnail, previews
from ..threads import imports, run_in
from .base import ImportFailed, ImportRequest, ProgressFn, SourceImporter
from .linked_file import LinkedFile
from .local_file import LocalFile

__all__ = [
    "IMPORTERS",
    "ImportFailed",
    "ImportRequest",
    "ProgressFn",
    "SourceImporter",
    "run_import",
]

#: The first importer that can handle a request gets it.
IMPORTERS: list[SourceImporter] = [LinkedFile(), LocalFile()]


async def run_import(request: ImportRequest, progress: ProgressFn = lambda _: None) -> Source:
    """Import a video, save the source, and prepare what the interface shows of it."""
    importer = next((i for i in IMPORTERS if i.can_handle(request)), None)
    if importer is None:
        raise ImportFailed("unsupported_format", "Nothing can import this.")
    source = await importer.run(request, progress)

    def finish() -> None:
        if request.source is None:
            store.create_source(source)
        else:
            store.update_source(source)
        make_thumbnail(source)
        previews.get(source)

    await run_in(imports, finish)
    return source
