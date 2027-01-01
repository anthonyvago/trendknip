"""Every source of pictures. A new one is added here."""

from __future__ import annotations

from .ai import AiImage
from .ai_video import AiVideo
from .base import PictureSource
from .drawn import Drawn
from .own import OwnFootage
from .stock import Pexels, Pixabay


def sources() -> dict[str, PictureSource]:
    every: tuple[PictureSource, ...] = (
        Drawn(),
        OwnFootage(),
        Pexels(),
        Pixabay(),
        AiImage(),
        AiVideo(),
    )
    return {source.id: source for source in every}
