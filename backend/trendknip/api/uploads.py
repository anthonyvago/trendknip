"""Receive a file from a form without keeping it in memory or in the system's temp folder.

Starlette's own form parser writes an upload to a temporary file first. A video would
then be written twice, possibly to a drive that has no room for it.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import BinaryIO

from fastapi import Request
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header

from .errors import api_error


class _FilePart:
    """Writes the content of the ``file`` field and ignores everything else."""

    def __init__(self, target: BinaryIO) -> None:
        self.filename: str | None = None
        self.complete = False
        self._target = target
        self._header_name = b""
        self._header_value = b""
        self._writing = False

    def callbacks(self) -> dict[str, object]:
        return {
            "on_part_begin": self._on_part_begin,
            "on_header_field": self._on_header_field,
            "on_header_value": self._on_header_value,
            "on_header_end": self._on_header_end,
            "on_part_data": self._on_part_data,
            "on_part_end": self._on_part_end,
        }

    def _on_part_begin(self) -> None:
        self._header_name = self._header_value = b""
        self._writing = False

    def _on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_name += data[start:end]

    def _on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_value += data[start:end]

    def _on_header_end(self) -> None:
        if self._header_name.lower() == b"content-disposition":
            _, options = parse_options_header(self._header_value)
            if options.get(b"name") == b"file" and b"filename" in options and not self.filename:
                self.filename = options[b"filename"].decode("utf-8", errors="replace")
                self._writing = True
        self._header_name = self._header_value = b""

    def _on_part_data(self, data: bytes, start: int, end: int) -> None:
        if self._writing:
            self._target.write(data[start:end])

    def _on_part_end(self) -> None:
        self.complete = self.complete or self._writing


async def receive_file(request: Request, target: Path) -> str:
    """Write the ``file`` field of a form to ``target`` and return its file name."""
    kind, options = parse_options_header(request.headers.get("content-type"))
    if kind != b"multipart/form-data" or b"boundary" not in options:
        raise api_error(422, "unreadable_media", "Expected a form with a file.")

    with target.open("wb") as handle:
        part = _FilePart(handle)
        parser = MultipartParser(options[b"boundary"], part.callbacks())  # type: ignore[arg-type]
        try:
            async for chunk in request.stream():
                await asyncio.to_thread(parser.write, chunk)
        except MultipartParseError as exc:
            raise api_error(422, "unreadable_media", "The upload is damaged.") from exc
    if part.filename is None or not part.complete:
        raise api_error(422, "unreadable_media", "The form has no complete file.")
    return part.filename
