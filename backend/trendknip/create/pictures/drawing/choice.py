"""Which picture fits the words of a scene. By rules, so it needs no AI."""

from __future__ import annotations

import re
from collections.abc import Sequence

import numpy as np

from ..base import Wish
from .details import Details, number_of

#: Beginnings of words, in English and Dutch. Two words with a dash have to follow each other.
_PLACES: dict[str, str] = {
    "course": "obby parkour obstacle hindernis jump sprong spring sprint run running rent race"
    " level platform lava chase achtervolg escape ontsnap checkpoint finish",
    "town": "village dorp town island eiland world wereld houses huizen build bouw landscape"
    " landschap farm boerderij kingdom koninkrijk castle kasteel server",
    "room": "room kamer bedroom slaapkamer computer screen scherm desk bureau laptop typing"
    " typt online chat bed gamer player speler account game",
    "corridor": "corridor gang hallway hall school hospital ziekenhuis basement kelder dungeon"
    " kerker tunnel maze doolhof abandoned verlaten haunted spook creepy prison gevangenis",
    "street": "street straat city stad car auto cars neon building gebouw downtown road weg"
    " taxi traffic verkeer shop winkel",
    "forest": "forest bos tree boom bomen woods jungle oerwoud nature natuur camping leaves",
    "talk": "talk praat says zegt friend vriend together samen meet ontmoet argue ruzie people"
    " mensen group groep family familie laugh lacht conversation gesprek whisper fluister"
    " stranger vreemde",
    "space": "space ruimte rocket raket planet planeet stars sterren galaxy astronaut alien"
    " orbit ufo spaceship ruimteschip",
    "sea": "sea zee ocean oceaan boat boot ship schip water wave golf pirate piraat sail beach"
    " strand river rivier",
    "map": "map kaart route journey reis explore zoektocht quest expedition compass kompas",
    "hills": "alone alleen walks loopt leaves vertrekt sunset zonsondergang sunrise mountain"
    " hill heuvel goodbye afscheid silhouette moon maan horizon",
    "window": "rain regen window raam cry huilt misses mist memory herinnering lonely eenzaam",
}
_THINGS: dict[str, str] = {
    "chest": "chest schatkist treasure schat loot",
    "key": "key sleutel",
    "trophy": "trophy beker prize prijs winner winnaar won gewonnen champion kampioen",
    "phone": "phone telefoon mobiel notification melding",
    "gift": "gift cadeau present surprise verrassing",
    "door": "door deur portal poort",
    "heart": "heart hart love liefde",
    "coins": "coin munt money geld gold goud rich rijk",
    "letter": "letter brief note briefje envelope",
}
_NIGHT = "night nacht midnight middernacht dark donker evening avond"
_RAIN = "rain regen storm thunder onweer"
_SNOW = "snow sneeuw winter frozen bevroren"
_MANY = "group groep people mensen crowd friends vrienden family familie three drie everyone"
_TWO = "two twee friend vriend together samen talk praat meet ontmoet brother broer sister zus"

_FEELINGS: dict[str, str] = {
    "tense": "scared bang fear angst danger gevaar creepy scary eng spook haunted scream gil"
    " chase achtervolg trapped gevangen dark donker monster hide verstop warning waarschuwing",
    "sad": "sad verdriet cry huil lost verloor alone alleen lonely eenzaam miss goodbye afscheid"
    " died overleden sorry never nooit",
    "mysterious": "secret geheim mystery mysterie strange vreemd hidden verborgen unknown onbekend"
    " nobody niemand disappear verdwe odd raar weird code ancient oude",
    "exciting": "win won race fast snel jump spring finally eindelijk biggest grootste epic record"
    " battle strijd explode ontplof suddenly plotseling run ren",
    "happy": "happy blij laugh lach friend vriend smile glimlach party feest love liefde hug"
    " knuffel fun leuk thank bedank",
    "calm": "quiet stil slow rustig morning ochtend every elke normal gewoon peaceful",
}
#: Everything that can be drawn, as in ``settings.SETTINGS``.
NAMES = (*_PLACES, "thing")

#: When nothing in the words helps.
_BY_MOOD: dict[str, tuple[str, ...]] = {
    "calm": ("hills", "town", "forest", "sea", "talk"),
    "happy": ("course", "town", "talk", "sea"),
    "tense": ("corridor", "street", "forest", "course", "sea"),
    "sad": ("window", "hills", "room", "street"),
    "mysterious": ("forest", "corridor", "map", "hills", "room"),
    "exciting": ("course", "space", "street", "town"),
}
#: Shorter words have to match completely, or "car" would find "care".
_WHOLE = 5


def _count(words: Sequence[str], stems: str) -> int:
    return sum(
        any(w == stem or (len(stem) >= _WHOLE and w.startswith(stem)) for w in words)
        for stem in stems.split()
    )


def _words(text: str) -> list[str]:
    # "keys" is a key as well.
    words = re.findall(r"\w+", text.lower())
    return words + [w[:-1] for w in words if len(w) > 3 and w.endswith("s")]


def mood_of(wish: Wish) -> str:
    """The feeling of the words. A video without any has a mood of its own."""
    seen, said = _words(wish.text), _words(wish.spoken)
    scores = {mood: 2 * _count(seen, s) + _count(said, s) for mood, s in _FEELINGS.items()}
    best = max(scores, key=lambda mood: scores[mood])
    if scores[best]:
        return best
    if wish.look:
        return wish.look.mood
    moods = list(_FEELINGS)
    return moods[number_of("mood", wish.seed) % len(moods)]


def details_of(wish: Wish, thing: str | None = None) -> Details:
    seen, said = _words(wish.text), _words(wish.spoken)
    weather = wish.look.weather if wish.look else "clear"
    return Details(
        people=3 if _count(seen, _MANY) else 2 if _count(seen, _TWO) else 1,
        thing=thing or thing_of(seen, said),
        night=bool(_count(seen, _NIGHT)),
        rain=bool(_count(seen, _RAIN)) or weather == "rain",
        snow=bool(_count(seen, _SNOW)) or weather == "snow",
        sad=mood_of(wish) == "sad",
    )


def thing_of(seen: Sequence[str], said: Sequence[str]) -> str:
    return max(
        _THINGS, key=lambda name: 2 * _count(seen, _THINGS[name]) + _count(said, _THINGS[name])
    )


def ranked(wish: Wish) -> list[str]:
    """Everything the app can draw, the best for this scene first."""
    seen, said = _words(wish.text), _words(wish.spoken)
    scores: dict[str, float] = {
        name: 3 * _count(seen, s) + _count(said, s) for name, s in _PLACES.items()
    }
    things = _THINGS[thing_of(seen, said)]
    scores["thing"] = 3 * _count(seen, things) + _count(said, things)
    # What the scene shows goes first, then the places of the look, then the mood.
    for rank, place in enumerate(wish.look.places if wish.look else ()):
        scores[place] += 2 - 0.2 * rank
    fitting = _BY_MOOD[mood_of(wish)]
    rng = np.random.default_rng(number_of("choice", wish.seed, wish.scene))
    luck = dict(zip(scores, rng.random(len(scores)).tolist(), strict=True))
    return sorted(
        scores, key=lambda n: scores[n] + 0.6 * (n in fitting) + 0.3 * luck[n], reverse=True
    )
