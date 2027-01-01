"""What a scene shows, read from its words by rules, and which setting draws that.

The writer of a story mostly says it in fixed words (create/shows.py). This checks that
against what is really spoken, and does the whole work for a story the user typed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from ...shows import Action, Kind, Place, Shot, Shows, Thing, ThingColour, Time, Who
from ..base import Wish
from .details import Details, number_of

# Words in English and Dutch. Forms are written out, because "car" would find "care".
_PLACES: dict[Place, str] = {
    "course": "obby obbies parkour course parcours obstacle obstacles hindernisbaan lava"
    " checkpoint checkpoints platform platforms finish finishline level levels racetrack baan",
    "tower": "tower towers toren torens skyscraper wolkenkrabber stairs staircase trap castle"
    " kasteel",
    "town": "town village dorp stadje house houses huis huizen garden tuin farm boerderij"
    " neighbourhood buurt yard square plein",
    "room": "room kamer bedroom slaapkamer computer laptop screen scherm keyboard toetsenbord"
    " desk bureau bed home thuis server lobby",
    "corridor": "corridor corridors hallway hallways gang hall school hospital ziekenhuis basement"
    " kelder dungeon kerker tunnel maze doolhof prison gevangenis inside binnen classroom lokaal",
    "street": "street streets straat straten city stad road weg traffic verkeer car cars auto"
    " taxi bus shop winkel",
    "forest": "forest forests bos bossen woods jungle oerwoud tree trees boom bomen path pad",
    "hills": "hill hills heuvel heuvels mountain mountains berg bergen field veld grass gras"
    " meadow wei horizon sunset zonsondergang",
    "beach": "beach strand sand zand island eiland palm shore kust",
    "sea": "sea zee ocean oceaan boat boot ship schip waves golven sail zeil",
    "space": "space ruimte moon maan planet planeet rocket raket spaceship ruimteschip astronaut"
    " galaxy stars sterren alien ufo",
    "cave": "cave caves grot grotten cavern mine mijn underground ondergronds",
    "library": "library libraries bibliotheek bookshelves bookshelf boekenkast boekenkasten",
    "window": "raindrops window raam rain regen",
    "map": "map kaart route atlas compass kompas",
}
_KINDS: dict[Kind, str] = {
    "door": "door doors deur deuren deurtje gate poort entrance ingang exit uitgang",
    "sign": "sign signs bord bordje signpost notice poster plaque",
    "chest": "chest chests schatkist kist treasure schat",
    "key": "key keys sleutel sleutels",
    "coins": "coin coins munt munten money geld gold goud robux",
    "trophy": "trophy trophies beker prize prijs cup medal medaille",
    "phone": "phone telefoon mobile mobiel notification melding",
    "letter": "letter brief note briefje envelope envelop paper papier page",
    "gift": "gift gifts cadeau cadeautje present package pakje box doos",
    "heart": "heart hart hearts",
    "button": "button buttons knop knoppen switch schakelaar lever hendel",
    "light": "lamp lamps lantern lantaarn lightbulb spotlight",
    "flag": "flag vlag finish finishline goal",
    "portal": "portal portals portaal vortex",
    "clock": "clock klok timer countdown alarm stopwatch",
    "crown": "crown kroon",
    "wall": "wall walls muur muren",
    "gap": "gap hole gat kuil kloof pit abyss afgrond",
    "fire": "fire campfire vuur kampvuur flames vlammen",
    "crystal": "crystal crystals kristal kristallen gem gems diamond diamonds diamant edelsteen"
    " edelstenen gemstone",
    "creature": "creature creatures wezen wezentje monster monsters monstertje alien aliens ghost"
    " spook geest dragon draak draakje dog hond hondje puppy cat kat poes kitten bird vogel rabbit"
    " konijn owl uil mouse muis animal dier dieren fairy elf goblin",
    "robot": "robot robots android machine",
    "shelf": "shelf shelves bookshelf bookshelves boekenkast boekenkasten plank planken",
    "photo": "photo photos picture pictures foto fotos selfie selfies",
    "camera": "camera cameras fototoestel",
    "bear": "bear beer teddy teddybear teddybeer knuffel knuffelbeer toy toys speelgoed doll pop",
}
#: From what says most to what says least.
_ACTIONS: dict[Action, str] = {
    "falls": "fall falls fell falling fallen slipped slips tripped trips val valt viel vallen"
    " gevallen struikelt struikelde",
    "climbs": "climb climbs climbed climbing klim klimt klom klimmen geklommen",
    "jumps": "jump jumps jumped jumping leap leaps leaped leapt spring springt sprong springen"
    " gesprongen",
    "opens": "open opens opened opening unlock unlocks unlocked opent opende openen geopend",
    "picks_up": "pick picks picked grab grabs grabbed lifts lifted pakt pakte raapt raapte",
    "points": "point points pointed pointing touch touches touched touching wijst wees raakt raakte",
    "cheers": "cheer cheers cheered celebrate celebrates celebrated won wins winner juicht juichte"
    " juichen gewonnen wint",
    "runs": "run runs ran running rush rushes rushed race races raced racing sprint sprints"
    " sprinted chase chases chased chasing flees fled hurried ren rent rende renden rennen holt",
    "sits_sad": "cry cries cried crying sad sadly sits sat huilt huilde huilen verdrietig zit zat",
    "stops": "stop stops stopped stopt stopte stopten froze freezes halted bleef",
    "turns": "turn turns turned turning draait draaide omdraaide",
    "talks": "talk talks talked talking say says said ask asks asked answered shout shouts shouted"
    " whisper whispers whispered tell tells told praat praatte praten zegt zei vraagt vroeg riep"
    " roept fluistert fluisterde antwoordde vertelt vertelde called",
    "looks": "look looks looked looking see sees saw seen stare stares stared staring watch watches"
    " watched notice notices noticed read reads find finds found spots spotted kijkt keek kijken"
    " ziet zag staart staarde leest las vindt vond",
    "walks": "walk walks walked walking went goes enter enters entered came comes follows followed"
    " loopt liep lopen gaat ging kwam komt volgt volgde",
    "stands": "stand stands stood standing wait waits waited waiting staat stond wacht wachtte",
}
_TO_OPEN = ("door", "chest", "letter", "gift")
_TO_PICK_UP = (
    *("key", "coins", "trophy", "phone", "letter", "gift", "heart", "crown", "clock"),
    "photo",
    "camera",
)
#: These easily say less than another word in the same sentence.
_WEAK = ("looks", "walks", "stands", "talks", "sits_sad")

_GROUP = (
    "everyone everybody iedereen players spelers people mensen crowd group groep family familie"
    " friends vrienden kids kinderen children they team others anderen"
)
_TWO = (
    "two twee friend vriend vriendin together samen brother broer sister zus stranger vreemde both"
)
_ONE = (
    "boy girl kid child man woman player figure character hero person he she him her his someone"
    " somebody jongen meisje kind vrouw speler held hij zij hem haar iemand"
)
_EMPTY = "empty leeg lege deserted verlaten"
_PLURAL = frozenset(
    [
        "renden",
        "rennen",
        "liepen",
        "lopen",
        "gingen",
        "gaan",
        "kwamen",
        "komen",
        "stonden",
        "staan",
        "zaten",
        "zitten",
        "keken",
        "kijken",
        "zagen",
        "zien",
        "sprongen",
        "springen",
        "vielen",
        "vallen",
        "klommen",
        "klimmen",
        "waren",
        "zijn",
        "hadden",
        "hebben",
    ]
)
_NOT = frozenset(
    [
        "not",
        "never",
        "no",
        "nobody",
        "nothing",
        "without",
        "don't",
        "didn't",
        "doesn't",
        "can't",
        "couldn't",
        "won't",
        "cannot",
        "niet",
        "nooit",
        "geen",
        "niemand",
        "niets",
        "zonder",
        *("nearly", "almost", "bijna"),
    ]
)
_TIMES: dict[Time, str] = {
    "night": "night nights nacht midnight middernacht dark donker donkere moonlight stars",
    "evening": "evening avond sunset zonsondergang dusk schemering",
    "day": "morning ochtend day dag noon middag sunny zonnig daylight",
}
_COLOURS: dict[ThingColour, str] = {
    "red": "red rood rode",
    "orange": "orange oranje",
    "yellow": "yellow geel gele",
    "gold": "gold golden goud gouden",
    "green": "green groen groene",
    "blue": "blue blauw blauwe",
    "purple": "purple paars paarse",
    "pink": "pink roze",
    "brown": "brown bruin bruine wooden houten",
    "black": "black zwart zwarte dark",
    "white": "white wit witte",
    "grey": "grey gray grijs grijze stone stenen",
}
_RAIN = "rain rains rained raining regen regent storm thunder onweer"
_SNOW = "snow snowy sneeuw winter frozen bevroren"

_FEELINGS: dict[str, str] = {
    "tense": "scared bang fear angst danger gevaar creepy scary eng enge spook haunted scream"
    " screamed gilde chase chased trapped gevangen dark donker monster hide verstopte warning"
    " waarschuwing locked",
    "sad": "sad verdriet verdrietig cry cried huilde lost verloor alone alleen lonely eenzaam"
    " missed goodbye afscheid sorry",
    "mysterious": "secret geheim mystery mysterie strange vreemd vreemde hidden verborgen unknown"
    " onbekend whispered whisper fluisterde nobody niemand disappeared verdween odd raar weird code ancient oude why",
    "exciting": "win won race fast fastest snel jump jumped finally eindelijk biggest grootste epic"
    " record battle suddenly plotseling running ran",
    "happy": "happy blij laughed lachte friend vriend smiled party feest love hug knuffel fun leuk"
    " thanked bedankte cheered",
    "calm": "quiet stil slow rustig morning ochtend normal gewoon peaceful",
}

#: Everything a ``ref`` can start with.
NAMES = (
    *("stage", "course", "tower", "town", "room", "corridor", "street", "forest", "talk", "thing"),
    *("space", "sea", "map", "hills", "window"),
)


def _sets(words: dict[str, str]) -> dict[str, frozenset[str]]:
    return {name: frozenset(text.split()) for name, text in words.items()}


_PLACE_WORDS = _sets({str(k): v for k, v in _PLACES.items()})
_KIND_WORDS = _sets({str(k): v for k, v in _KINDS.items()})
_ACTION_WORDS = _sets({str(k): v for k, v in _ACTIONS.items()})
_FEELING_WORDS = _sets(_FEELINGS)
_COLOUR_WORDS = _sets({str(k): v for k, v in _COLOURS.items()})


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", text.lower().replace("\u2019", "'"))


def _has(words: Iterable[str], wanted: str) -> bool:
    return not frozenset(wanted.split()).isdisjoint(words)


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def _place(words: Sequence[str]) -> Place | None:
    """The place that most words name, and of those the first."""
    best = max(_PLACES, key=lambda p: (sum(w in _PLACE_WORDS[p] for w in words), -_first(words, p)))
    return best if any(w in _PLACE_WORDS[best] for w in words) else None


def _first(words: Sequence[str], place: Place) -> int:
    return next((i for i, w in enumerate(words) if w in _PLACE_WORDS[place]), len(words))


def _action(words: Sequence[str]) -> Action | None:
    for action in _ACTIONS:
        for i, word in enumerate(words):
            if word in _ACTION_WORDS[action] and not _NOT.intersection(words[max(0, i - 3) : i]):
                # "The open door" and "a stop sign" are not something somebody does.
                before = words[i - 1] if i else ""
                if word in ("open", "stop", "race", "level") and before in (
                    "the",
                    "an",
                    "a",
                    "de",
                    "een",
                ):
                    continue
                return action
    return None


#: "Found a strange feather", "vond een oude veer": what follows is special, whatever it is.
_SPECIAL = re.compile(
    r"\b(?:found|finds|find|noticed|spotted|held|holds|holding|grabbed|grabs|touched|dropped|saw|sees"
    r"|picked up|picks up|discovered|vond|vindt|zag|ziet|pakte|pakt|ontdekte|hield)"
    r"\s+(?:a|an|the|een|de|het|one|this|that)\s+((?:[^\W\d_]+\s+){0,3}[^\W\d_]+)",
    re.IGNORECASE,
)
#: A new part of the sentence starts here.
_ENDS = frozenset(
    [
        "that",
        "which",
        "who",
        "with",
        "on",
        "in",
        "at",
        "under",
        "behind",
        "and",
        "or",
        "but",
        "to",
        "of",
        "from",
        "near",
        "next",
        "beside",
        "inside",
        "die",
        "dat",
        "met",
        "op",
        "onder",
        "achter",
        "en",
        "of",
        "maar",
        "naar",
        "van",
        "bij",
        "naast",
    ]
)
_AFTER_THROUGH = frozenset(
    ["de", "het", "een", "mijn", "zijn", "haar", "hun", "ons", "onze", "die", "dat", "deze", "dit"]
)


#: After these a thing is not there, or not there any more.
_GONE = "gone missing disappeared vanished weg verdwenen verdween kwijt"
_ABSENT = re.compile(r"\b(?:not there|no longer there|wasn't there|niet meer|er niet)\b")


def _gone(text: str) -> set[Kind]:
    """What the text says is not there. That must not be in the picture."""
    kinds: set[Kind] = set()
    for sentence in re.split(r"[.!?;]", text.lower().replace("\u2019", "'")):
        words = _words(sentence)
        gone = _has(words, _GONE) or _ABSENT.search(sentence)
        for kind in _KINDS:
            place = next((i for i, w in enumerate(words) if w in _KIND_WORDS[kind]), None)
            if place is None:
                continue
            if gone or _has(words[max(0, place - 2) : place], "no geen without zonder"):
                kinds.add(kind)
    return kinds


def _things(text: str) -> list[Thing]:
    words = _words(text)
    place = _place(words)
    found: dict[Kind, Thing] = {}
    for i, word in enumerate(words):
        for kind in _KINDS:
            if word in _KIND_WORDS[kind] and kind not in found:
                if kind == "wall" and i and any(words[i - 1] in w for w in _PLACE_WORDS.values()):
                    continue  # the walls of the cave are there already
                if kind == "shelf" and place == "library":
                    continue
                if word == "door" and words[i + 1 : i + 2] and words[i + 1] in _AFTER_THROUGH:
                    continue  # Dutch for "through"
                near = words[max(0, i - 3) : i]
                colour = next(
                    (c for w in reversed(near) for c in _COLOURS if w in _COLOUR_WORDS[c]), None
                )
                said = (
                    re.search(r"[\"\u201c']([\w !?&.-]{1,10})[\"\u201d']", text)
                    if kind == "sign"
                    else None
                )
                found[kind] = Thing(kind=kind, colour=colour, word=said[1] if said else "")
    if not found and (special := _something_special(text)):
        return [special]
    return list(found.values())[:2]


def _something_special(text: str) -> Thing | None:
    """A thing without a drawing gets a block that glows, in the colour of the words."""
    match = _SPECIAL.search(text)
    if not match:
        return None
    words = _words(match[1])
    end = next((i for i, w in enumerate(words) if w in _ENDS), len(words))
    words = words[:end]
    known = (_ONE, _TWO, _GROUP, _NO_DRAWING, *_PLACES.values())
    if not words or any(_has([words[-1]], text) for text in known):
        return None
    colour = next((c for w in words for c in _COLOURS if w in _COLOUR_WORDS[c]), None)
    return Thing(kind="block", colour=colour)


def _who(words: Sequence[str]) -> Who | None:
    # "Nobody saw it" is about somebody. "There was nobody" is not.
    alone = _has(words, "was were is are er") and not _has(words, f"{_ONE} saw knew zag wist")
    if _has(words, _EMPTY) or (_has(words, "nobody niemand") and alone):
        return "nobody"
    if _has(words, "two twee both allebei"):
        return "two"
    if _has(words, _GROUP):
        return "group"
    # Dutch says it with the verb: "ze renden" is more than one.
    if _has(words, "ze zij we wij") and any(w in _PLURAL for w in words):
        return "group"
    if _has(words, _TWO):
        return "two"
    return "one" if _has(words, _ONE) else None


def _time(words: Sequence[str]) -> Time | None:
    return next((time for time, text in _TIMES.items() if _has(words, text)), None)


def shows_of(wish: Wish) -> Shows:
    """What the picture of this scene has to show. What is spoken wins when it is clear."""
    seen, said = _words(wish.text), _words(wish.spoken)
    given = wish.shows
    said_action, said_things = _action(said), _things(wish.spoken)
    if given:
        action: Action = given.action
        if said_action and said_action not in _WEAK and said_action != action:
            action = said_action
        things = list(given.things)
        place: Place = _place(said) or given.place
        if _place(said) not in (None, given.place) and _is_told_earlier(wish, given.place):
            place = given.place
        who: Who = given.who
        time, shot = given.time, given.shot
    else:
        found = _action(seen)
        if found is None or (found in _WEAK and said_action and said_action not in _WEAK):
            found = said_action or found
        action = found or "stands"
        things = _things(wish.text)
        place = _place(seen) or _place(said) or _told_place(wish)
        who = _who(seen) or _who(said) or "one"
        time, shot = _time(seen) or _time(said) or _told_time(wish), None
    # A thing that is spoken about has to be there, in the colour that is said.
    colours = {thing.kind: thing.colour for thing in said_things if thing.colour}
    things = [t.model_copy(update={"colour": colours.get(t.kind, t.colour)}) for t in things]
    missing = [thing for thing in said_things if thing.kind not in {t.kind for t in things}]
    if not given:
        # The wish can be the same for a whole story, so what is said goes first.
        told = {thing.kind for thing in said_things}
        things = [t for t in things if t.kind in told] + [t for t in things if t.kind not in told]
        things = [*missing, *things]
    else:
        things = [*things, *missing]
    if given and missing and said_action in ("opens", "picks_up", "stops", "points"):
        things = [*missing, *things]
    gone = _gone(wish.spoken)
    things = [thing for thing in things if thing.kind not in gone]
    if gone and action == "stands":
        action = "turns"  # looks around for it
    if action in ("opens", "picks_up"):
        # The key is picked up, and the chest is opened.
        fits = _TO_OPEN if action == "opens" else _TO_PICK_UP
        things.sort(key=lambda thing: thing.kind not in fits)
        if not things or things[0].kind not in fits:
            action = "looks"
    if who == "nobody" and (wish.scene == 0 or _was_empty(wish)):
        who = "one"
    if who == "nobody":
        action = "stands"
    if action == "talks" and who == "one" and not things:
        who = "two"
    things = [_as_before(wish, thing) for thing in things[:2]]
    return Shows(
        place=place,
        things=things,
        who=who,
        action=action,
        time=time,
        shot=shot or _next_shot(wish, action),
    )


def _as_before(wish: Wish, thing: Thing) -> Thing:
    """The green door of the first scene is still green in the third."""
    if thing.colour is None:
        for text, shows in reversed(wish.story[: wish.scene]):
            for earlier in (*(shows.things if shows else ()), *_things(text)):
                if earlier.kind == thing.kind and earlier.colour:
                    return thing.model_copy(update={"colour": earlier.colour})
    return thing


def _is_told_earlier(wish: Wish, place: Place) -> bool:
    """Whether the writer keeps the story there, so one word does not move it."""
    return any(
        shows and shows.place == place for i, (_, shows) in enumerate(wish.story) if i != wish.scene
    )


def _told_place(wish: Wish) -> Place:
    """Where the story is when this scene does not say it."""
    before = list(reversed(wish.story[: wish.scene]))
    for text, shows in (*before, *wish.story[wish.scene + 1 :]):
        if place := (shows.place if shows else None) or _place(_words(text)):
            return place
    if place := _place(_words(wish.subject)):
        return place
    if wish.look and wish.look.places:
        return wish.look.places[0]
    if _has(_words(wish.subject), "roblox minecraft fortnite game games gaming spel spellen"):
        return "course"
    by_mood: tuple[Place, ...] = ("town", "hills", "forest", "street", "beach")
    return by_mood[number_of("place", wish.seed) % len(by_mood)]


def _told_time(wish: Wish) -> Time | None:
    for text, shows in reversed(wish.story[: wish.scene]):
        if time := (shows.time if shows else None) or _time(_words(text)):
            return time
    return None


def _was_empty(wish: Wish) -> bool:
    """One scene without people is enough for a video."""
    earlier = wish.story[: wish.scene]
    return any(s.who == "nobody" if s else _who(_words(text)) == "nobody" for text, s in earlier)


#: Too large for a block that stands for them, so the face has to tell it.
_NO_DRAWING = (
    "rocket raket truck vrachtwagen plane vliegtuig helicopter train trein dinosaur dinosaurus"
    " whale walvis shark haai giant reus storm tornado explosion ontploffing"
)
_SWITCHED = {
    "off": r"\b(?:went out|goes out|turned off|switched off|went dark|ging\w* uit|gaat uit|doofde\w*)\b",
    "on": r"\b(?:lit up|lights up|turned on|switched on|went on|came on|ging\w* aan|gaat aan|licht\w* op)\b",
}


def feeling_of(wish: Wish) -> str:
    """What the faces show. Only from what is said, not from the mood of the video."""
    if feeling := _feeling_in(wish.spoken):
        return feeling
    said = _words(wish.spoken)
    # "He did not say a word": nothing to laugh about.
    return "plain" if _NOT.intersection(said) else ""


def _next_shot(wish: Wish, action: Action) -> Shot:
    """Another view than the scene before, so the same place does not get dull."""
    order: tuple[Shot, ...] = ("wide", "low", "wide", "close", "wide", "behind")
    shot = order[wish.scene % len(order)]
    if shot == "behind" and action not in ("looks", "stops", "opens", "stands"):
        return "low"
    if shot == "close" and action in ("runs", "jumps", "climbs", "falls", "walks"):
        return "wide"
    return shot


def mood_of(wish: Wish) -> str:
    """The feeling of the words of this scene. Without any, that of the whole video."""
    return _feeling_in(f"{wish.text} {wish.spoken}") or video_mood(wish)


def video_mood(wish: Wish) -> str:
    """One for all scenes, because it decides the colours and the place stays the same."""
    if wish.look:
        return wish.look.mood
    told = " ".join(text for text, _ in wish.story) or f"{wish.text} {wish.spoken}"
    moods = list(_FEELINGS)
    return _feeling_in(told) or moods[number_of("mood", wish.seed) % len(moods)]


def _feeling_in(text: str) -> str | None:
    words = _words(text)
    scores = {mood: sum(w in _FEELING_WORDS[mood] for w in words) for mood in _FEELINGS}
    best = max(scores, key=lambda mood: scores[mood])
    return best if scores[best] else None


# --------------------------------------------------------------------------
# Choosing
# --------------------------------------------------------------------------

#: Somebody alone who does this, without anything else, has a setting of its own that
#: moves through the place.
_OF_THEIR_OWN: dict[tuple[Place, Action], str] = {
    ("course", "runs"): "course",
    ("course", "jumps"): "course",
    ("tower", "climbs"): "tower",
    ("tower", "jumps"): "tower",
    ("tower", "runs"): "tower",
    ("room", "stands"): "room",
    ("room", "looks"): "room",
    ("corridor", "walks"): "corridor",
    ("corridor", "runs"): "corridor",
    ("street", "walks"): "street",
    ("forest", "walks"): "forest",
    ("hills", "walks"): "hills",
    ("space", "stands"): "space",
    ("space", "looks"): "space",
}


def setting_of(shows: Shows) -> str:
    """Which setting draws this."""
    place, alone = shows.place, not shows.things
    if alone and place in ("window", "map", "sea") and shows.who in ("nobody", "one"):
        return place
    if alone and shows.who == "nobody" and place in ("town", "space"):
        return place
    if alone and shows.who == "one" and (place, shows.action) in _OF_THEIR_OWN:
        return _OF_THEIR_OWN[place, shows.action]
    if alone and shows.action == "talks" and place == "town":
        return "talk"
    if shows.who == "nobody" and place == "plain" and len(shows.things) == 1:
        return "thing"
    return f"stage:{place}"


def details_of(wish: Wish, shows: Shows) -> Details:
    seen = _words(f"{wish.text} {wish.spoken}")
    weather = wish.look.weather if wish.look else "clear"
    amazed = not shows.things and shows.place != "space" and _has(_words(wish.spoken), _NO_DRAWING)
    special = any(thing.kind in ("block", "creature") for thing in shows.things)
    return Details(
        people={"nobody": 1, "one": 1, "two": 2, "group": 3}[shows.who],
        thing=shows.things[0].kind if shows.things else None,
        night=shows.time == "night",
        rain=_has(seen, _RAIN) or weather == "rain",
        snow=_has(seen, _SNOW) or weather == "snow",
        sad=mood_of(wish) == "sad" or shows.action == "sits_sad",
        shows=shows.model_dump(),
        feeling="surprised" if amazed or special else feeling_of(wish),
        amazed=amazed,
        switch=next((s for s, p in _SWITCHED.items() if re.search(p, wish.spoken.lower())), ""),
    )
