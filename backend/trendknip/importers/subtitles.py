"""Subtitles the user already has, to use instead of transcribing."""

from __future__ import annotations

import re
from pathlib import Path

from .. import paths

MAX_BYTES = 5 * 1024 * 1024

_TIME = r"\d{1,3}:\d{2}:\d{2}[,.]\d{1,3}"
_CUE = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}.*\n[^\S\n]*\S", re.MULTILINE)


class BadSubtitles(ValueError):
    """The file is not a usable .srt."""


def store_subtitles(original: Path, source_id: str) -> Path:
    """Check an .srt and keep a UTF-8 copy with the source."""
    try:
        if original.suffix.lower() != ".srt" or not original.is_absolute():
            raise BadSubtitles("Only .srt files are supported.")
        if not original.is_file() or original.stat().st_size > MAX_BYTES:
            raise BadSubtitles("The file is missing or too large.")
        text = _decode(original.read_bytes())
    except (OSError, ValueError) as exc:
        raise BadSubtitles(str(exc)) from exc
    if not _CUE.search(text):
        raise BadSubtitles("The file has no subtitles with times.")

    target = paths.source_media_dir(source_id) / "subtitles.srt"
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    partial.write_text(text, encoding="utf-8")
    return partial.replace(target)


def _decode(data: bytes) -> str:
    """Most files are UTF-8; older ones use the Windows character set."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")
