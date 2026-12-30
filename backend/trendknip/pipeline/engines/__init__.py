"""Speech recognition engines.

One implementation today. The protocol exists because whisper.cpp may join it
for Apple Silicon (SPECIFICATION.md, 7.3).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from ...config import WhisperSettings
from ..transcript import Transcript

__all__ = ["TranscriptionEngine"]


class TranscriptionEngine(Protocol):
    def transcribe(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        *,
        on_progress: Callable[[float], None],
        cancelled: Callable[[], bool],
    ) -> Transcript:
        """Turn 16 kHz mono audio into words.

        Every word needs a measured start and end: clip boundaries, trimming,
        and captions all depend on them. An engine that only knows times per
        sentence does not qualify. Audio without speech gives an empty
        transcript. Raises ``JobCancelled`` soon after ``cancelled`` turns true.
        """
        ...
