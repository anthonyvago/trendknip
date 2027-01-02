"""What a text says about a look, by rules in Dutch and English.

For a text file, and for the description that a page gives of itself. Nothing of the text
itself is kept: only words from the lists of a look come out.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from .. import look

#: Beginnings of words, so "forests" and "bossen" count too.
PLACES: Mapping[look.Place, str] = {
    "course": "obby obstacle parkour platformer hindernis",
    "town": "village town farm dorp boerderij",
    "street": "city cities street downtown skyscraper stad steden straat neon wolkenkrabber",
    "forest": "forest woods jungle tree bos bossen oerwoud bomen",
    "hills": "hill mountain meadow field desert canyon berg heuvel weiland veld woestijn",
    "room": "room kitchen bedroom classroom house office kamer keuken klas huis kantoor",
    "corridor": "corridor hallway basement dungeon gang kelder kerker",
    "sea": "sea ocean beach island boat ship underwater zee oceaan strand eiland boot schip",
    "space": "space planet star rocket galaxy ruimte planeet sterren raket heelal",
}
LIGHTS: Mapping[look.Light, str] = {
    "night": "night midnight dark darkness nacht middernacht donker duister",
    "evening": "evening sunset dusk avond zonsondergang schemering",
    "day": "sunny daylight morning zonnig daglicht ochtend",
}
WEATHERS: Mapping[look.Weather, str] = {
    "rain": "rain rainy storm regen storm",
    "snow": "snow snowy winter ice sneeuw winter ijs",
}
MOODS: Mapping[look.Mood, str] = {
    "tense": "scary horror tense danger eng griezel spannend gevaar",
    "mysterious": "mysterious mystery secret magic mysterieus geheim magie",
    "happy": "happy fun funny cheerful colorful colourful blij vrolijk grappig kleurrijk",
    "sad": "sad lonely melancholy verdrietig eenzaam somber",
    "exciting": "action exciting epic fast battle race actie episch snel gevecht",
    "calm": "calm quiet peaceful cozy cosy rustig kalm vredig gezellig",
}
TONES: Mapping[look.Tone, str] = {
    "funny": "funny joke comedy hilarious grappig mop komedie",
    "scary": "scary horror creepy eng griezel horror",
    "epic": "epic legendary heroic episch legendarisch",
    "warm": "warm heartwarming cozy cosy hartverwarmend gezellig",
    "factual": "explained documentary facts tutorial uitleg documentaire feiten",
}
_SHORT = 4


def most[T: str](text: str, table: Mapping[T, str], count: int = 1) -> list[T]:
    """The names whose words are used most, in that order."""
    said = re.findall(r"[^\W\d_]+", text.lower())
    scores = {name: _score(said, words.split()) for name, words in table.items()}
    found = sorted((name for name in scores if scores[name]), key=lambda name: -scores[name])
    return found[:count]


def _score(said: Sequence[str], words: Sequence[str]) -> int:
    # Short words have to be complete: "eng" is not "English".
    return sum(
        any(one == word or (len(word) > _SHORT and one.startswith(word)) for word in words)
        for one in said
    )
