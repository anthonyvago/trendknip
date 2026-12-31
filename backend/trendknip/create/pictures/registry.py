"""Every source of pictures. A new one is added here."""

from __future__ import annotations

from .base import PictureSource
from .drawn import Drawn


def sources() -> dict[str, PictureSource]:
    every: tuple[PictureSource, ...] = (Drawn(),)
    return {source.id: source for source in every}
