"""What every importer has in common (SPECIFICATION.md, 7.1)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..db.models import Source

ProgressFn = Callable[[float], None]


class ImportFailed(RuntimeError):
    """``code`` is one of the error codes in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ImportRequest:
    path: Path | None = None
    #: An existing source that still needs its file.
    source: Source | None = None


class SourceImporter(Protocol):
    id: str

    def can_handle(self, request: ImportRequest) -> bool: ...

    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source: ...
