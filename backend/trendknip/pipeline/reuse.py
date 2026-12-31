"""Take over the transcript when a video is analysed again.

Transcribing takes most of the time, and another way to choose highlights does not
change what was said.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..db import store
from ..db.models import Job, Source
from ..files import write_text
from .editing import transcript_file

#: What else makes the same speech model give another text.
_SAME = ("model", "language")


def copy_transcript(job: Job, source: Source) -> None:
    """Give ``job`` the transcript of an earlier analysis, if that would come out the same.

    Subtitles are read in no time, so those are never copied.
    """
    if source.subtitles_path:
        return
    for earlier in store.list_jobs_for_source(source.id):
        file = transcript_file(earlier.id)
        if _heard_alike(earlier, job) and _is_newer(file, source):
            text = file.read_text(encoding="utf-8", errors="replace")
            if _is_from_speech(text):
                write_text(transcript_file(job.id), text)
                return


def _is_from_speech(text: str) -> bool:
    try:
        return bool(json.loads(text)["source"] == "whisper")
    except (ValueError, KeyError, TypeError):
        return False  # damaged, for example after a power cut


def _heard_alike(one: Job, other: Job) -> bool:
    return same_speech_settings(one.settings, other.settings)


def same_speech_settings(one: dict[str, Any], other: dict[str, Any]) -> bool:
    """Whether both would give the same transcript of the same sound."""
    return all(one.get("whisper", {}).get(key) == other["whisper"][key] for key in _SAME)


def forget_transcript(job_id: str) -> None:
    """Let a retry listen again, because the speech settings changed since."""
    transcript_file(job_id).unlink(missing_ok=True)


def _is_newer(file: Path, source: Source) -> bool:
    """Whether the transcript was made from the file the source has now."""
    try:
        made = datetime.fromtimestamp(file.stat().st_mtime, UTC)
    except OSError:
        return False
    return made.isoformat(timespec="seconds") >= source.file_changed_at
