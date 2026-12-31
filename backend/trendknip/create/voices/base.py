"""What a voice has to be able to do.

A new voice is an engine in :mod:`.registry`, and for one that is downloaded a model with a
licence and hashes in ``trendknip.models.VOICE_MODELS``. What the app asks of a voice is in
SPECIFICATION.md, 8.8: free, allowed for commercial use, and nobody's own voice.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from ..model import Language


class VoiceError(RuntimeError):
    """A text could not be read out. The message goes to the log, so without the text."""


@dataclass(frozen=True)
class Voice:
    #: The engine and what that engine knows it by, such as "system:Xander".
    id: str
    name: str
    language: Language
    gender: Literal["f", "m", ""] = ""


class VoiceEngine(Protocol):
    #: The first part of the ids of its voices. Never changes: it is stored.
    id: str

    def voices(self) -> list[Voice]:
        """What can be used now, the most natural first."""
        ...

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        """Write a WAV file. Raises :class:`VoiceError`, or ``ffmpeg.Cancelled``."""
        ...
