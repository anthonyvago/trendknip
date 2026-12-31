"""Speech recognition engines.

``faster_whisper`` uses the processor or an NVIDIA card. ``apple_gpu`` runs the same library
on the graphics chip of a Mac, where that proves to be better (SPECIFICATION.md, 7.3).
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
