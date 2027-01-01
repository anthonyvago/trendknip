"""The last resort of a video with real pictures: the words on a plain card."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from ..model import Cost, Picture
from .base import Fetch, SourceState, Wish
from .titles import colours_for, title_card

CARD = "card"
#: More words than this nobody reads next to the captions.
MOST_WORDS = 9


class Card:
    id = CARD
    kind: Literal["image", "video", "both"] = "image"

    def state(self) -> SourceState:
        return SourceState(ready=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        return Picture(source=self.id, ref=str(wish.scene), kind="image")

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        target = to.folder / f"{to.name}-card.png"
        return title_card(short(wish.spoken), colours_for(wish.seed, wish.look), target)


def short(text: str) -> str:
    """The first part of a sentence that stands on its own."""
    words = text.split()
    if len(words) <= MOST_WORDS:
        return text.strip()
    for end in range(MOST_WORDS, 2, -1):
        if re.search(r"[,.;:!?]$", words[end - 1]):
            return " ".join(words[:end]).rstrip(",;:")
    return " ".join(words[:MOST_WORDS]).rstrip(",;:") + "\u2026"
