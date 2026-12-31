"""Plots for stories, see ``prompts/plots_en_v1.txt`` and the same in Dutch.

A small model writes sentences, but no plot: nothing is at stake and the end does not answer
the beginning. So the app brings the plot, another one for every video. It can tell it by
itself, which needs no AI at all, or a model retells it in the world of the prompt.
"""

from __future__ import annotations

import random
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import cache

from ..providers.base import load_prompt
from .model import Language, Plan

VERSIONS: dict[Language, str] = {"en": "plots_en_v1", "nl": "plots_nl_v1"}

#: The parts of a story in order.
PARTS = ("opening", "goal", "problem", "clue", "attempt", "worse", "turn", "ending")
#: What a short video leaves out, the first one first.
_LEFT_OUT = ("goal", "worse", "attempt", "problem")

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

#: First names of nobody in particular, so five videos have five main characters. A voice of
#: that language has to say them well.
_SHE: dict[Language, tuple[str, ...]] = {
    "en": (
        *("Maya", "Ruby", "Layla", "Amara", "Priya", "Nina", "Grace", "Sofia", "Jade", "Naomi"),
        *("Zoe", "Hannah"),
    ),
    "nl": (
        *("Mila", "Noor", "Zoe", "Lotte", "Yara", "Sofie", "Nina", "Amira", "Fleur", "Samira"),
        *("Roos", "Lina"),
    ),
}
_HE: dict[Language, tuple[str, ...]] = {
    "en": (
        *("Leo", "Omar", "Max", "Marcus", "Ravi", "Diego", "Kofi", "Lucas", "Theo", "Jamal"),
        *("Oscar", "Eli"),
    ),
    "nl": (
        *("Finn", "Milo", "Sem", "Omar", "Hugo", "Tijn", "Ravi", "Luca", "Bram", "Kai"),
        *("Youssef", "Daan"),
    ),
}


@dataclass(frozen=True)
class Plot:
    id: str
    fits: frozenset[str]
    tones: frozenset[str]
    #: The word that is planted early and comes back at the end.
    clue: str
    #: Parts that a later one points back to.
    needs: frozenset[str]
    title: str
    lines: dict[str, str]

    @property
    def is_true(self) -> bool:
        return bool(self.fits & TRUE)


@cache
def everything(language: Language = "en") -> tuple[Plot, ...]:
    plots = []
    for block in load_prompt(VERSIONS[language]).split("\n\n"):
        lines = [line for line in block.splitlines() if line and not line.startswith("#")]
        if not lines:
            continue
        name, fits, tones, clue, needs = (part.strip() for part in lines[0].split("|"))
        sets = [frozenset(words.split()) for words in (fits, tones, needs)]
        told = dict(zip(PARTS, lines[2:], strict=True))
        plots.append(Plot(name, sets[0], sets[1], clue, sets[2], lines[1], told))
    return tuple(plots)


def named(plot: str, language: Language = "en") -> Plot | None:
    return next((one for one in everything(language) if one.id == plot), None)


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


#: Words of a subject that say nothing about what the story is about.
_GENERAL = re.compile(
    r"stor(?:y|ies)|tales?|verha(?:al|len|altjes?)|videos?|filmpjes?|films?|shorts?|clips?|"
    r"youtube|tiktok|vira(?:l|le|al)|different|verschillende?|own|eigen|good|goed|goede|nice|"
    r"leuke?|mooie?|cool|coole|made|verzonnen|bedacht|based|about|over|with|voor|some|"
    r"funny|grappige?|scary|enge?|spooky|exciting|spannende?|sad|droevige?|trieste?|calm|"
    r"rustige?|happy|vrolijke?|mysterious|mysterieuze?|kids?|kinderen|children|made-up",
    re.IGNORECASE,
)


def _about(plan: Plan) -> set[str]:
    """What the subject asks for besides "a funny Roblox story"."""
    words = re.findall(r"[^\W\d_]{3,}", plan.subject.lower())
    game = re.compile(_KINDS["game"], re.IGNORECASE)
    known = {"the", "and", "een", "het", "van", "for", "that", "this", "all", "alle", "any"}
    return {
        word
        for word in words
        if word not in known and not _GENERAL.fullmatch(word) and not game.fullmatch(word)
    }


def _is_about(plot: Plot, words: Collection[str]) -> bool:
    told = " ".join(plot.lines.values()).lower()
    return all(re.search(rf"\b{re.escape(word[: max(4, len(word) - 2)])}", told) for word in words)


def tellable(plan: Plan, prompt: str) -> list[Plot]:
    """The plots that are what the prompt asks for, as they are. Empty when it asks for
    something else: then somebody has to write."""
    kind = kind_of(plan, prompt)
    if kind in TRUE or has_own_plot(plan):
        return []
    about = _about(plan)
    return [
        plot
        for plot in everything(plan.language)
        if not plot.is_true
        and (kind != "game" or "game" in plot.fits)
        # A story in a game is not what "a story" means.
        and (kind == "game" or about or "game" not in plot.fits)
        and _is_about(plot, about)
    ]


def pick(
    plan: Plan,
    prompt: str,
    seed: str,
    *,
    tone: str = "",
    used: Collection[str] = (),
    words: int = 0,
) -> Plot | None:
    """One that fits and was not used yet. None when the user brings a plot. ``words`` is how
    long the story has to be when the app tells it."""
    if has_own_plot(plan):
        return None
    kind = kind_of(plan, prompt)
    worlds = {world for world, stems in _WORLDS.items() if _has(plan.subject, stems)}
    order = tellable(plan, prompt)
    if not order:
        order = [
            plot
            for plot in everything(plan.language)
            if kind in plot.fits or (kind == "any" and worlds & plot.fits)
        ]
    random.Random(seed).shuffle(order)  # noqa: S311 - variety, not a secret
    recent = list(used)

    def fit(plot: Plot) -> tuple[int, bool, float, bool]:
        # The one that was used longest ago, when all of them were.
        last = max((n for n, name in enumerate(recent, 1) if name == plot.id), default=0)
        length = _count(plot, parts_near(plot, words)) if words else 0
        too_far = max(0.0, abs(length - words) - _ROOM * words)
        return last, tone not in plot.tones if tone else False, too_far, not worlds & plot.fits

    return min(order, key=fit)


#: How far from the asked length a plot may be: the voice makes up for this.
_ROOM = 0.12


def _count(plot: Plot, parts: Collection[str]) -> int:
    return sum(len(plot.lines[part].split()) for part in parts)


def most_words(plots: Sequence[Plot], count: int) -> int:
    """How long this many different stories can all be, at most."""
    return sorted((_count(plot, PARTS) for plot in plots), reverse=True)[count - 1]


def parts_near(plot: Plot, words: int) -> list[str]:
    """The parts that come nearest to this number of words."""
    spare = [part for part in _LEFT_OUT if part not in plot.needs]
    versions = [
        [part for part in PARTS if part not in spare[:out]] for out in range(len(spare) + 1)
    ]
    return min(versions, key=lambda parts: abs(_count(plot, parts) - words))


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

    language: Language = "en"

    def tell(self, lines: Sequence[str]) -> list[str]:
        """The name comes before "he", also when the line that had it was left out."""
        told, is_known = [], False
        for line in lines:
            first = _SLOT.search(line.replace("{friend}", "        "))
            if first and not is_known:
                is_known = True
                if "{hero}" not in line and (name := _OF_HIM.get(first[1])):
                    line = f"{line[: first.start()]}{{{name}}}{line[first.end() :]}"
            told.append(self.fill(line))
        return told

    def fill(self, line: str) -> str:
        if self.is_chosen:
            he, his, him = self.hero, _of(self.hero, self.language), self.hero
        elif self.language == "nl":
            he, his, him = ("ze", "haar", "haar") if self.is_she else ("hij", "zijn", "hem")
        else:
            he, his, him = ("she", "her", "her") if self.is_she else ("he", "his", "him")
        # A choice is the same everywhere in the story of this main character.
        rng = random.Random(f"{self.hero} {self.friend}")  # noqa: S311
        line = _CHOICE.sub(lambda match: rng.choice(match[1].split("|")), line)
        values = {"hero": self.hero, "friend": self.friend, "he": he, "his": his, "him": him}
        values["hero_s"] = _of(self.hero, self.language)
        # By replacing, because a name of the user can hold anything.
        text = _SLOT.sub(lambda match: values[match[1]], line)
        return _START.sub(lambda match: match[0].upper(), text)


_CHOICE = re.compile(r"\[([^\]]+)\]")
_SLOT = re.compile(r"\{(hero|friend|he|his|him|hero_s)\}")
_OF_HIM = {"he": "hero", "him": "hero", "his": "hero_s"}
_START = re.compile(r"^[a-z]|(?<=[.!?] )[a-z]")


def _of(name: str, language: Language) -> str:
    if name[-1:].lower() in "sxz":
        return f"{name}'"
    return f"{name}s" if language == "nl" and name[-1:].lower() not in "aiouy" else f"{name}'s"


def cast_for(
    seed: str,
    chosen: Sequence[str] = (),
    taken: Collection[str] = (),
    language: Language = "en",
) -> Cast:
    """Names that the user chose go first, and no other video of this prompt has them."""
    rng = random.Random(seed)  # noqa: S311
    she, he = _SHE[language], _HE[language]
    free = [name for name in (*she, *he) if name.lower() not in taken and name not in chosen]
    names = [*chosen, *rng.sample(free, 2)] if len(free) > 1 else [*chosen, she[0], he[0]]
    return Cast(names[0], names[1], names[0] in she, names[0] not in (*she, *he), language)
