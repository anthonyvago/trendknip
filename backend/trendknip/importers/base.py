"""What every importer has in common."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..db.models import Source

#: Receives how far the import is, from 0 to 1. Called from any thread.
ProgressFn = Callable[[float], None]


class ImportFailed(RuntimeError):
    """An import failed. ``code`` is an error code from docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ImportRequest:
    #: The file to import. None when the importer has to fetch it.
    path: Path | None = None
    #: The source this video belongs to, whose title, channel, and link stay.
    source: Source | None = None
    #: The file is a temporary one of our own, so it can be moved instead of copied.
    owned: bool = False
    #: Name to show. By default the name of the file.
    filename: str | None = None


class SourceImporter(Protocol):
    id: str

    def can_handle(self, request: ImportRequest) -> bool: ...

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source:
        """Get the video into the media folder. The caller saves the source."""
        ...
