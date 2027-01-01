"""Every source of pictures. A new one is added here, when it is free."""

from __future__ import annotations

from .base import PictureSource
from .drawn import Drawn
from .own import OwnFootage
from .stock import Pexels, Pixabay

#: Of earlier versions. Pictures of these that are there stay, and no new ones come.
GONE = frozenset({"ai_image", "ai_video"})


def sources() -> dict[str, PictureSource]:
    every: tuple[PictureSource, ...] = (Drawn(), OwnFootage(), Pixabay(), Pexels())
    return {source.id: source for source in every}
