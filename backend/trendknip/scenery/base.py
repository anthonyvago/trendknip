"""What every setting has in common."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

import numpy as np

from .look import Look


@dataclass(frozen=True)
class Details:
    """What the words of a scene ask for, as far as it can be drawn."""

    people: int = 1
    #: One of the things of the setting "object".
    thing: str | None = None
    night: bool = False
    rain: bool = False
    snow: bool = False
    #: Words for a text card.
    words: tuple[str, ...] = ()


class Setting(ABC):
    """One kind of moving picture. The same numbers always give the same picture."""

    name: ClassVar[str]
    #: For the AI that chooses, and for the user.
    description: ClassVar[str]

    def __init__(
        self,
        rng: np.random.Generator,
        look: Look,
        duration_s: float,
        details: Details,
        cast: np.random.Generator | None = None,
    ) -> None:
        self.rng = rng
        self.look = look
        self.duration_s = duration_s
        self.details = details
        #: Decides who the people are, so they stay the same in a whole video.
        self.cast = cast or rng
        self.prepare()

    @abstractmethod
    def prepare(self) -> None: ...

    @abstractmethod
    def draw(self, canvas: Any, t: float) -> None: ...
