"""What a voice has to be able to do.

A new voice is an engine in :mod:`.registry`, and for one that is downloaded a model with a
licence and hashes in ``trendknip.models.VOICE_MODELS``. What the app asks of a voice is in
SPECIFICATION.md, 8.8: allowed for commercial use, and offered for this by its maker.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from ..model import Language

Age = Literal["", "young", "middle", "old"]


class VoiceError(RuntimeError):
    """A text could not be read out. The message goes to the log, so without the text."""

    def __init__(self, message: str, code: str = "voice_failed") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Voice:
    #: The engine and what that engine knows it by, such as "system:Xander".
    id: str
    name: str
    language: Language
    gender: Literal["f", "m", ""] = ""
    description: str = ""
    age: Age = ""
    accent: str = ""
    #: English words such as warm, calm, and lively.
    styles: tuple[str, ...] = ()
    #: Where a free sample is. Only for the app, which fetches it when the user listens.
    sample: str = ""
    #: From a description of the user.
    is_made: bool = False


class VoiceEngine(Protocol):
    #: The first part of the ids of its voices. Never changes: it is stored.
    id: str

    def voices(self) -> list[Voice]:
        """What can be used now, the most natural first."""
        ...

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        """Write a sound file. Raises :class:`VoiceError`, or ``ffmpeg.Cancelled``."""
        ...


@dataclass(frozen=True)
class Wanted:
    """What the list of voices has to fit."""

    language: Language
    gender: str = ""
    age: str = ""
    search: str = ""


@dataclass(frozen=True)
class ServiceState:
    ready: bool
    #: Why it is not ready, or what went wrong with the list.
    error_code: str | None = None
    #: What the key of the user is for. Empty when that is not known.
    plan: Literal["free", "paid", ""] = ""


class VoiceService(Protocol):
    """A company that reads out a text, with the key of the user. This costs money, so nothing
    but ``maker`` and the sample that the user pays for may call ``say``."""

    id: str
    #: US dollars for 1000 characters, about.
    price_per_1000: float

    def state(self) -> ServiceState: ...

    def find(self, wanted: Wanted) -> list[Voice]:
        """The ready-made voices for this, the best known first. Costs nothing."""
        ...

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None: ...
