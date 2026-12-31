"""Plots for stories, see ``prompts/plots_v1.txt``.

A small model writes sentences, but no plot: nothing is at stake and the end does not answer
the beginning. So the app brings the plot, another one for every video, and the model retells
it in the world of the prompt.
"""

from __future__ import annotations

import random
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import cache

from ..providers.base import load_prompt
from .model import Plan

VERSION = "plots_v1"

#: The parts of a story in order.
PARTS = ("opening", "goal", "problem", "clue", "attempt", "worse", "turn", "ending")
#: What a short video leaves out, the first one first.
_LEFT_OUT = ("goal", "worse", "attempt")

#: What a subject is, by its words in English and Dutch. The first that fits.
_KINDS = {
    "tips": r"tips?|advice|advies|how to|hoe je",
    "history": r"histor\w*|geschiedenis|century|eeuw|ancient|middeleeuw\w*|medieval",
    "facts": r"facts?|feit(?:en|jes)?|weetjes|expla\w+|uitleg\w*|leg uit|science|wetenschap",
    "game": r"roblox|minecraft|fortnite|gam(?:e|es|ing|er|ers)|obby|obbies|spel(?:letje)?s?",
}
#: These tell something true, so the user has to check it.
TRUE = frozenset({"tips", "history", "facts"})
_WORLDS = {
    "school": r"school\w*|class\w*|klas\w*|teachers?|juf|meester|leraar",
    "sport": r"sport\w*|foot\w*|voetbal\w*|race\w*|gym|training|team",
    "food": r"food|eten|kok|cook\w*|koken|chefs?|restaurant|bak\w+|recipes?|recept\w*",
    "work": r"work|job|baan|werk|office|kantoor|nachtdienst|night shift",
}

#: What makes a story one about a game.
GAME_WORDS = (
    *("server", "lobby", "avatar", "badge", "obby", "checkpoint", "leaderboard", "admin"),
    *("level", "chat", "player", "speler", "game", "spawn", "pixel", "respawn", "ronde"),
)

#: First names of nobody in particular, so five videos have five main characters.
_SHE = ("Mila", "Noor", "Zoe", "Ivy", "Lotte", "Ada", "Yara", "Sofie", "Nina", "Jade", "Amira")
_HE = ("Finn", "Milo", "Sem", "Omar", "Hugo", "Tijn", "Ravi", "Otis", "Luca", "Bram", "Kai")


@dataclass(frozen=True)
class Plot:
    id: str
    fits: frozenset[str]
    tones: frozenset[str]
    #: The word that is planted early and comes back at the end.
    clue: str
    lines: dict[str, str]

    @property
    def is_true(self) -> bool:
        return bool(self.fits & TRUE)


@cache
def everything() -> tuple[Plot, ...]:
    plots = []
    for block in load_prompt(VERSION).split("\n\n"):
        lines = [line for line in block.splitlines() if line and not line.startswith("#")]
        if not lines:
            continue
        name, fits, tones, clue = (part.strip() for part in lines[0].split("|"))
        told = dict(zip(PARTS, lines[1:], strict=True))
        plots.append(Plot(name, frozenset(fits.split()), frozenset(tones.split()), clue, told))
    return tuple(plots)


def named(plot: str) -> Plot | None:
    return next((one for one in everything() if one.id == plot), None)


def kind_of(plan: Plan, prompt: str) -> str:
    """``game``, one of :data:`TRUE`, or ``any``."""
    text = f"{plan.subject} {prompt}"
    return next((kind for kind, words in _KINDS.items() if _has(text, words)), "any")


def _has(text: str, words: str) -> bool:
    return re.search(rf"\b(?:{words})\b", text, re.IGNORECASE) is not None


_TOLD = re.compile(r"\b(?:who|where|when|waarin|waar|die|dat|wanneer)\b", re.IGNORECASE)
_TOLD_WORDS = 7


def has_own_plot(plan: Plan) -> bool:
    """The user says what happens, such as "a dog who finds a door". Then that is told."""
    return len(plan.subject.split()) >= _TOLD_WORDS and _TOLD.search(plan.subject) is not None


def pick(
    plan: Plan, prompt: str, seed: str, *, tone: str = "", used: Collection[str] = ()
) -> Plot | None:
    """One that fits and was not used yet. None when the user brings a plot."""
    if has_own_plot(plan):
        return None
    kind = kind_of(plan, prompt)
    worlds = {world for world, words in _WORLDS.items() if _has(plan.subject, words)}
    fitting = [plot for plot in everything() if kind in plot.fits]
    if kind == "any":
        fitting += [plot for plot in everything() if worlds & plot.fits and plot not in fitting]
    order = list(fitting)
    random.Random(seed).shuffle(order)  # noqa: S311 - variety, not a secret
    recent = list(used)

    def fit(plot: Plot) -> tuple[int, bool, bool]:
        # The one that was used longest ago, when all of them were.
        last = max((n for n, name in enumerate(recent, 1) if name == plot.id), default=0)
        return last, tone not in plot.tones if tone else False, not worlds & plot.fits

    return min(order, key=fit)


def parts_for(scenes: int) -> list[str]:
    left_out = _LEFT_OUT[: max(0, len(PARTS) - max(5, scenes))]
    return [part for part in PARTS if part not in left_out]


@dataclass(frozen=True)
class Cast:
    hero: str
    friend: str
    is_she: bool = True

    #: Chosen by the user, so the app does not know which word fits.
    is_chosen: bool = False

    def fill(self, line: str) -> str:
        he, his, him = ("she", "her", "her") if self.is_she else ("he", "his", "him")
        if self.is_chosen:
            he, his, him = self.hero, f"{self.hero}'s", self.hero
        values = {"hero": self.hero, "friend": self.friend, "he": he, "his": his, "him": him}
        text = line.format(**values)
        return text[0].upper() + text[1:]


def cast_for(seed: str, chosen: Sequence[str] = (), taken: Collection[str] = ()) -> Cast:
    """Names that the user chose go first, and no other video of this prompt has them."""
    rng = random.Random(seed)  # noqa: S311
    free = [name for name in (*_SHE, *_HE) if name.lower() not in taken and name not in chosen]
    names = [*chosen, *rng.sample(free, 2)] if len(free) > 1 else [*chosen, "Mila", "Finn"]
    return Cast(names[0], names[1], names[0] in _SHE, names[0] not in (*_SHE, *_HE))
