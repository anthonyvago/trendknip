"""What every setting has in common."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

import numpy as np

from .details import Details
from .look import Look


class Setting(ABC):
    """One kind of moving picture. The same numbers always give the same picture."""

    name: ClassVar[str]
    #: What is to be seen.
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
