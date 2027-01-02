"""Real pictures or drawn ones: what a prompt asks for, in Dutch and English, by rules."""

from __future__ import annotations

import re

from .facts import Kind
from .model import Style

_REAL = re.compile(
    r"\b(?:(?:photo-?)?realistic|real(?:-life)? (?:people|person|footage|videos?|things|life)"
    r"|live[- ]action|filmed|stock (?:footage|videos?)|documentary|realistische?|levensecht"
    r"|echte? (?:mensen|personen|beelden|video['’]?s|filmpjes|dingen|opnames)|gefilmde?"
    r"|stockbeelden|documentaire)\b",
    re.IGNORECASE,
)
_DRAWN = re.compile(
    r"\b(?:roblox|minecraft|fortnite|obby|among us|cartoons?"
    r"|animat(?:ed|ion|ions|ie|ies)|geanimeerde?|anime|hand-?drawn|drawn|getekende?|tekenfilm\w*"
    r"|comics?|strip(?:verhaal|figuur|figuren)|blocky|blokjes\w*|pixel ?art|illustrat(?:ed|ion)"
    r"|geïllustreerde?|lego|playmobil|poppetjes)\b",
    re.IGNORECASE,
)
#: In an ad this is what somebody sells, and not how it has to look.
_GAMES = re.compile(r"\b(?:(?:video ?)?games?|gaming|gameplay|gamers?)\b", re.IGNORECASE)
#: About something that exists, so a drawing is not what people expect.
_ABOUT_REAL_THINGS = re.compile(
    r"\b(?:tips?|tricks?|how (?:to|do|does|can|an?|the|you|your)|explain\w*|explanation|tutorials?"
    r"|facts?|did you know|history|recipes?|review|workouts?|travel\w*|lifehacks?|life hacks?"
    r"|mistakes|ways to|benefits|why (?:you|do|does|is|are)|uitleg\w*|leg uit|uitleggen"
    r"|hoe (?:je|een|de|het|werkt|maak|kun)|feiten|feitjes|weetjes|wist je|geschiedenis|recept\w*"
    r"|reizen|reistips|fouten|manieren om|voordelen|waarom (?:je|is|zijn|een|de|het))\b",
    re.IGNORECASE,
)
_STORY = re.compile(
    r"\b(?:story|stories|tale|fairy ?tale|verhaal|verhalen|verhaaltjes?|sprookjes?)\b",
    re.IGNORECASE,
)


def style_of(prompt: str, kind: Kind) -> Style:
    if _REAL.search(prompt):
        return "realistic"
    if _DRAWN.search(prompt):
        return "drawn"
    if kind != "story":
        return "realistic"
    if _GAMES.search(prompt):
        return "drawn"
    # "A scary story about how to survive" is still made up.
    if _ABOUT_REAL_THINGS.search(prompt) and not _STORY.search(prompt):
        return "realistic"
    return ""
