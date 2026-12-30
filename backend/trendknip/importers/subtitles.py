"""Subtitles the user already has, to use instead of transcribing."""

from __future__ import annotations

from pathlib import Path

from .. import files, paths
from ..pipeline import srt
from ..pipeline.srt import BadSubtitles


def store_subtitles(original: Path, source_id: str) -> Path:
    """Check an .srt and keep a UTF-8 copy with the source."""
    if original.suffix.lower() != ".srt" or not original.is_absolute():
        raise BadSubtitles("Only .srt files are supported.")
    text = srt.read(original)
    if not srt.parse(text):
        raise BadSubtitles("The file has no subtitles with times.")

    target = paths.source_media_dir(source_id) / "subtitles.srt"
    files.write_text(target, text)
    return target
