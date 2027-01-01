"""What a source of pictures has to be able to do.

The core asks the sources that the user allows, in their order, and the drawn backgrounds
last. It cuts, moves, and joins what it gets, so a source only finds and fetches. All
methods are called in a worker thread.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from ..look import Character, Look
from ..model import Cost, Picture
from ..shows import Shows


class PictureError(RuntimeError):
    """A source cannot deliver. ``code`` is an error code from docs/API.md.

    ``final`` means that asking for another scene has no use either, such as a wrong key.
    """

    def __init__(self, code: str, message: str, *, final: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.final = final


@dataclass(frozen=True)
class SourceState:
    """Whether the source can be used now, and what the user has to know about it."""

    ready: bool
    error_code: str | None = None
    needs_key: bool = False
    costs: bool = False
    #: Whether something of the story leaves the computer.
    online: bool = False
    #: Whether an AI makes the pictures, so they can look real and are not.
    synthetic: bool = False


@dataclass(frozen=True)
class Wish:
    """The picture that one scene asks for."""

    #: What should be seen, in English. It can be empty.
    text: str
    #: What the whole creation is about, in the words of the user.
    subject: str
    #: How long the scene lasts.
    duration_s: float
    #: What is said meanwhile, for the mood. It stays on the computer unless ``online``.
    spoken: str
    #: The place of the video in the creation, and of the scene in the video, from 0.
    video: int
    scene: int
    #: The same for all scenes of a video, so they can look alike, and other for each video.
    seed: int
    #: The same as ``text`` in words from fixed lists, for drawing. None when it has to
    #: follow from ``text`` and ``spoken``.
    shows: Shows | None = None
    #: What is said and shown in every scene, in order, so the place can stay the same.
    story: tuple[tuple[str, Shows | None], ...] = ()
    #: What the user wants to see. Without them the source chooses.
    look: Look | None = None
    #: The first one is the main character.
    cast: tuple[Character, ...] = ()
    #: Real people and things, and nothing drawn.
    real: bool = False


@dataclass(frozen=True)
class Fetch:
    """Where to put a file, and how to say how far it is or hear that nobody waits."""

    folder: Path
    #: Name without a suffix. The source chooses the suffix.
    name: str
    progress: Callable[[float], None] = lambda _: None
    cancelled: Callable[[], bool] = lambda: False


class PictureSource(Protocol):
    #: As in ``Picture.source``. Never changes: it is stored.
    id: str
    #: Which kinds it gives.
    kind: Literal["image", "video", "both"]

    def state(self) -> SourceState: ...

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        """What these pictures cost at most. None when it is free."""
        ...

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """Choose something that fits, and not one of ``used``. None when there is nothing.

        Costs no money: what does, happens in :meth:`fetch`.
        """
        ...

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        """Get or make the file. It has at least 1080 x 1920 pixels in the part that is
        used where the source can. A video lasts at least ``wish.duration_s`` from
        ``picture.from_s``.

        The answer can be outside ``to.folder``: the original of the user, or a shared
        copy. The core only reads such a file, and asks for it again when it has gone.

        Raises :class:`PictureError`, or ``ffmpeg.Cancelled``.
        """
        ...
