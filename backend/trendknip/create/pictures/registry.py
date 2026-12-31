"""Every source of pictures. A new one is added here."""

from __future__ import annotations

from .base import PictureSource


def sources() -> dict[str, PictureSource]:
    return {}
