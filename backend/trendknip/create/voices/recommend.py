"""Which voice the app takes by itself: by rule, from the tone of the prompt.

Always one of the smallest set, which is also the fastest. So the first video waits for the
smallest download, and for no question about the rules of a licence.
"""

from __future__ import annotations

from ..model import Language, Plan
from .base import Voice
from .local import KITTEN

#: The best first. The next ones are for the next videos of the same prompt.
_FITTING: dict[Language, dict[str, str]] = {
    "en": {
        "": "danny martha vincent grace",
        "warm": "danny grace martha",
        "funny": "danny max edith",
        "scary": "vincent otis iris eleanor",
        "mysterious": "vincent iris otis eleanor",
        "exciting": "max danny diana",
        "epic": "otis diana vincent",
        "sad": "eleanor iris grace",
        "calm": "grace serena vincent",
        "factual": "martha danny eleanor",
    },
    "nl": {
        "": "sanne daan fenna bram",
        "warm": "sanne daan fenna",
        "funny": "fenna joris daan",
        "scary": "bram sanne joris",
        "mysterious": "bram sanne joris",
        "exciting": "daan fenna joris",
        "epic": "bram daan joris",
        "sad": "sanne bram",
        "calm": "sanne bram",
        "factual": "sanne bram daan",
    },
}


def tone_for(plan: Plan, kind: str) -> str:
    """``kind`` is that of the plot. An ad or an invitation is warm, and tips are to the point."""
    if plan.kind != "story":
        return "warm"
    return plan.tone or ("factual" if kind in ("tips", "facts", "history") else "")


def recommended(language: Language, tone: str, position: int = 1, *, varied: bool = False) -> Voice:
    """``varied``: the videos of one prompt are different stories, so they get other voices."""
    fitting = _FITTING[language]
    names = (fitting.get(tone) or fitting[""]).split()
    name = names[(position - 1) % len(names)] if varied else names[0]
    return next(v for v in KITTEN.voices() if v.id == f"{KITTEN.id}:{language}/{name}")
