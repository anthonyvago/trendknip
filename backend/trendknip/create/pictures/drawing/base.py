"""What every setting has in common."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

import numpy as np

from .details import Details
from .figures import Cast
from .look import Look
from .world import Camera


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
        cast: Cast | None = None,
        view: tuple[float, float] = (1.0, 1.0),
    ) -> None:
        self.rng = rng
        self.look = look
        self.duration_s = duration_s
        self.details = details
        #: Decides who the people are, so they stay the same in a whole video.
        self.cast = cast or Cast(rng)
        #: Height and distance of the camera, compared to the usual ones.
        self._view = view
        self.prepare()

    def camera(self, eye: Any, aim: Any, zoom: float, roll: float = 0.0) -> Camera:
        """Outdoors, where there is room to stand higher or further away."""
        high, far = self._view
        away = np.asarray(eye, np.float64) - np.asarray(aim, np.float64)
        place = np.asarray(aim, np.float64) + away * far
        place[1] = max(0.8, place[1] + (high - 1) * float(np.hypot(away[0], away[2])) * 0.5)
        return Camera.towards(place, aim, zoom, roll)

    @abstractmethod
    def prepare(self) -> None: ...

    @abstractmethod
    def draw(self, canvas: Any, t: float) -> None: ...
