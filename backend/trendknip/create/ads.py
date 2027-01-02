"""Ads, invitations, and announcements that the app writes itself, from the facts of the user.

A small model makes an ad vague: it forgets the name, the offer, and what somebody has to do.
So the app has the shape of a good one: a problem that people recognise, what it costs them,
the name, what they get, and what to do now with the name once more. Everything about the
company comes from :mod:`.facts`. The problems are about the viewer, not about the company.
"""

from __future__ import annotations

import random
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from . import ad_scenes
from .facts import Facts, Kind, Tongue
from .shows import Shows

Pair = tuple[str, ...]


@dataclass(frozen=True)
class Trade:
    """What people run into that somebody in this trade helps with."""

    words: str
    hooks: dict[Tongue, Pair]
    costs: dict[Tongue, Pair]
    #: Where it plays, and the thing in the first scenes.
    place: str = "town"
    thing: str = "phone"


TRADES = (
    Trade(
        r"photo\w*|foto\w*|camera|instagram\w*|editing|aesthetic",
        {
            "en": (
                "You take twenty photos, and you do not like one of them.",
                "It looked beautiful, until you saw your photo of it.",
            ),
            "nl": (
                "Je maakt twintig foto's, en er zit geen mooie tussen.",
                "Het zag er prachtig uit, tot je je foto terugkeek.",
            ),
        },
        {
            "en": (
                "So they stay in your phone, and nobody ever sees them.",
                "You scroll past the photos of others and think: how do they do that?",
            ),
            "nl": (
                "Dus blijven ze op je telefoon staan, en ziet niemand ze.",
                "Je kijkt naar de foto's van anderen en denkt: hoe doen ze dat?",
            ),
        },
        "room",
        "photo",
    ),
    Trade(
        r"bak(?:e|ery|es|ing|t|ken|kerij)|bread|brood|cake|taart\w*|pastr\w*|croissants?|koek\w*",
        {
            "en": (
                "You know that smell of bread that makes you stop walking.",
                "You smell fresh bread in the street, and you walk on.",
            ),
            "nl": (
                "Je kent die geur van brood waarvoor je even blijft staan.",
                "Je ruikt vers brood op straat, en je loopt door.",
            ),
        },
        {
            "en": ("Most mornings you walk past it, because there is no time.",),
            "nl": ("Meestal loop je door, want er is geen tijd.",),
        },
    ),
    Trade(
        r"bikes?|bicycles?|fiets\w*",
        {
            "en": (
                "Your bike has been standing there with a flat tyre for weeks.",
                "Your bike makes that sound again, and you pretend not to hear it.",
            ),
            "nl": (
                "Je fiets staat al weken met een lekke band in de schuur.",
                "Je fiets maakt weer dat geluid, en je doet alsof je niets hoort.",
            ),
        },
        {
            "en": ("So you walk, you wait for the bus, and you are late again.",),
            "nl": ("Dus loop je, wacht je op de bus, en kom je weer te laat.",),
        },
        "street",
        "clock",
    ),
    Trade(
        r"hair\w*|barber\w*|kapper\w*|kapsalon|knip\w*|salon|beauty|nails?|nagel\w*",
        {
            "en": (
                "You have been tying your hair up for three weeks now.",
                "Every morning the mirror says: it is time.",
            ),
            "nl": (
                "Je draagt je haar nu al drie weken in een staart.",
                "Elke ochtend zegt de spiegel: het is tijd.",
            ),
        },
        {
            "en": ("And still you put it off until next week.",),
            "nl": ("En toch stel je het weer uit tot volgende week.",),
        },
        "room",
        "clock",
    ),
    Trade(
        r"garden\w*|tuin\w*|hovenier\w*|lawns?|plants?|planten",
        {
            "en": ("You have a garden, and you never sit in it.",),
            "nl": ("Je hebt een tuin, en je zit er nooit.",),
        },
        {
            "en": ("The weeds win every weekend, and you keep the curtains closed.",),
            "nl": ("Het onkruid wint elk weekend, en jij houdt de gordijnen dicht.",),
        },
        "forest",
        "wall",
    ),
    Trade(
        r"dogs?|cats?|pets?|hond\w*|katten?|huisdier\w*|trimsalon|puppy\w*",
        {
            "en": ("You close the front door, and two brown eyes look at you.",),
            "nl": ("Je trekt de voordeur dicht, en twee bruine ogen kijken je aan.",),
        },
        {
            "en": ("All day at work you wonder who takes care of your dog.",),
            "nl": ("De hele dag vraag je je af hoe het thuis met je hond gaat.",),
        },
        "room",
        "creature",
    ),
    Trade(
        r"furniture|meubel\w*|lamps?|lampen|interior|interieur|vintage|second-hand|tweedehands",
        {
            "en": ("Your living room looks exactly like that of your neighbours.",),
            "nl": ("Jouw woonkamer lijkt precies op die van de buren.",),
        },
        {
            "en": ("The same table, the same lamp, from the same shop.",),
            "nl": ("Dezelfde tafel, dezelfde lamp, uit dezelfde winkel.",),
        },
        "room",
        "light",
    ),
    Trade(
        r"maths?|tutor\w*|exams?|homework|bijles\w*|huiswerk\w*|examens?|wiskunde|lessons?|les\w*",
        {
            "en": ("The exam comes closer, and the book is still closed.",),
            "nl": ("Het examen komt dichterbij, en het boek is nog dicht.",),
        },
        {
            "en": ("Reading the same page again does not make it clearer.",),
            "nl": ("Dezelfde bladzijde nog een keer lezen maakt het niet duidelijker.",),
        },
        "room",
        "clock",
    ),
    Trade(
        r"clean\w*|schoonma\w*|schoon|poets\w*|washing|wasserij",
        {
            "en": ("Visitors see it at once: that corner that nobody cleans.",),
            "nl": ("Bezoek ziet het meteen: die hoek die niemand schoonmaakt.",),
        },
        {
            "en": ("Everybody thinks that somebody else will do it.",),
            "nl": ("Iedereen denkt dat een ander het wel doet.",),
        },
        "corridor",
        "door",
    ),
    Trade(
        r"yoga|pilates|gym|fitness|sport\w*|workout|personal train\w*|meditati\w*",
        {
            "en": ("Your alarm goes off, and your shoulders are tired already.",),
            "nl": ("De wekker gaat, en je schouders zijn nu al moe.",),
        },
        {
            "en": ("You have been saying for months that you will start on Monday.",),
            "nl": ("Je zegt al maanden dat je maandag begint.",),
        },
        "room",
        "clock",
    ),
    Trade(
        r"restaurants?|caf[eé]s?|coffee|koffie\w*|lunch\w*|dinner|diner|eten|food|pizza\w*|soup|soep",
        {
            "en": ("It is six o'clock, and nobody knows what to eat.",),
            "nl": ("Het is zes uur, en niemand weet wat we eten.",),
        },
        {
            "en": ("So it becomes the same thing as last Tuesday.",),
            "nl": ("Dus wordt het weer hetzelfde als vorige dinsdag.",),
        },
        "room",
        "clock",
    ),
    Trade(
        r"cars?|auto\w*|garages?|phones?|telefoon\w*|laptops?|computers?|repair\w*|repar\w*",
        {
            "en": ("It still works, as long as you hold it in exactly the right way.",),
            "nl": ("Hij doet het nog, zolang je hem precies goed vasthoudt.",),
        },
        {
            "en": ("One day it stops, and always on the wrong day.",),
            "nl": ("Op een dag houdt het op, en altijd op de verkeerde dag.",),
        },
    ),
    Trade(
        r"flowers?|bloem\w*|florist|gifts?|cadeau\w*|jewel\w*|sieraden|candles?|kaarsen",
        {
            "en": ("The party is tonight, and you still have no present.",),
            "nl": ("Het feest is vanavond, en je hebt nog geen cadeau.",),
        },
        {
            "en": ("So you buy the same bottle of wine as everybody else.",),
            "nl": ("Dus koop je dezelfde fles wijn als iedereen.",),
        },
        "street",
        "gift",
    ),
    Trade(
        r"clothes|clothing|fashion|kleding|kleren|mode|shoes|schoenen|dresses|jurken",
        {
            "en": ("A wardrobe full of clothes, and nothing to wear.",),
            "nl": ("Een kast vol kleren, en niets om aan te trekken.",),
        },
        {
            "en": ("So every morning it is the same sweater again.",),
            "nl": ("Dus wordt het elke ochtend weer dezelfde trui.",),
        },
        "room",
        "shelf",
    ),
    Trade(
        r"paint\w*|schilder\w*|plumb\w*|loodgieter\w*|renovat\w*|verbouw\w*|roofs?|dak\w*|klus\w*",
        {
            "en": ("That job in your house has been on the list for a year.",),
            "nl": ("Die klus in huis staat al een jaar op je lijstje.",),
        },
        {
            "en": ("Every weekend you look at it, and every weekend it stays.",),
            "nl": ("Elk weekend kijk je ernaar, en elk weekend blijft het zo.",),
        },
        "room",
        "wall",
    ),
    Trade(
        r"account\w*|boekhoud\w*|administrati\w*|tax\w*|belasting\w*|invoices?|facturen",
        {
            "en": ("The pile of papers on your desk does not get any smaller.",),
            "nl": ("De stapel papier op je bureau wordt er niet kleiner op.",),
        },
        {
            "en": ("And it takes your free evenings, one after another.",),
            "nl": ("En hij kost je de ene vrije avond na de andere.",),
        },
        "room",
        "letter",
    ),
)

#: For a skill of any kind: "edit your photos", "make your own candles".
_ANY_SKILL: dict[Tongue, tuple[str, str]] = {
    "en": (
        "You want to {skill}, and you do not know where to start.",
        "So you put it off, and next month you still cannot do it.",
    ),
    "nl": (
        "Je wilt iets nieuws leren, en je weet niet waar je moet beginnen.",
        "Dus stel je het uit, en volgende maand kun je het nog niet.",
    ),
}
_ANY: dict[Tongue, tuple[str, str]] = {
    "en": (
        "You have been meaning to sort this out for a long time.",
        "And every week it moves to the next week.",
    ),
    "nl": (
        "Je neemt je al een hele tijd voor om dit te regelen.",
        "En elke week wordt het weer volgende week.",
    ),
}

#: The shapes of an ad. Each is an order of parts; a part without a fact is left out.
SHAPES: dict[str, tuple[str, ...]] = {
    "problem": (
        "hook",
        "cost",
        "turn",
        "does",
        "learn",
        "result",
        "proof",
        "whom",
        "offer",
        "call",
    ),
    "familiar": ("hook", "familiar", "cost", "turn", "does", "learn", "result", "offer", "call"),
    "offer-first": ("hook", "turn", "does", "learn", "offer", "whom", "proof", "call"),
    "for-whom": ("hook", "cost", "whom-first", "does", "learn", "result", "proof", "offer", "call"),
    "imagine": ("hook", "cost", "otherwise", "turn", "does", "learn", "result", "offer", "call"),
    "short": ("hook", "turn", "does", "learn", "offer", "call"),
    "proof": ("hook", "cost", "turn", "proof", "does", "learn", "whom", "offer", "call"),
    "today": ("hook", "cost", "familiar", "turn", "does", "learn", "result", "whom", "call"),
}

_LINES: dict[Tongue, dict[str, Pair]] = {
    "en": {
        "familiar": ("Sound familiar?", "You are not the only one."),
        "turn": ("That is why there is {name}.", "Then you find {name}.", "{name} changes that."),
        "otherwise": ("It can be different.", "It does not have to stay that way."),
        "learn": ("You learn to {skill}.", "Here you learn to {skill}."),
        "result": ("So you can {result}.",),
        "whom": ("Made for {audience}.", "Especially for {audience}."),
        "whom-first": ("{name} is there for {audience}.",),
        "proof": ("{proof}.",),
        "offer": ("{offer}.",),
        "web": ("Go to {contact} and look for yourself: {name}.",),
        "phone": ("Call {contact} and ask for {name}.",),
        "visit": ("Come and see {name} {where}.", "You find {name} {where}. Come by this week."),
        "works": ("{name} works {where}. Look it up today.",),
        "call": ("Look up {name} and start today.", "Start today, with {name}."),
    },
    "nl": {
        "familiar": ("Herkenbaar?", "Je bent niet de enige."),
        "turn": ("Daarom is er {name}.", "En dan is er {name}.", "{name} verandert dat."),
        "otherwise": ("Dat kan anders.", "Dat hoeft niet zo te blijven."),
        "learn": ("Hier leer je {skill}.",),
        "result": ("Zo kun je {result}.",),
        "whom": ("Gemaakt voor {audience}.", "Speciaal voor {audience}."),
        "whom-first": ("{name} is er voor {audience}.",),
        "proof": ("{proof}.",),
        "offer": ("{offer}.",),
        "web": ("Ga naar {contact} en kijk zelf: {name}.",),
        "phone": ("Bel {contact} en vraag naar {name}.",),
        "visit": ("Kom langs bij {name} {where}.", "Je vindt {name} {where}. Kom deze week langs."),
        "works": ("{name} werkt {where}. Zoek het vandaag nog op.",),
        "call": ("Zoek {name} op en begin vandaag.", "Begin vandaag, met {name}."),
    },
}

_EVENTS: dict[Kind, dict[Tongue, tuple[tuple[str, str], ...]]] = {
    "invitation": {
        "en": (
            ("hook", "Keep this date free: {when}."),
            ("turn", "You are invited{event} {name}."),
            ("does", "{does}"),
            ("offer", "{offer}."),
            ("visit", "Where? {where}."),
            ("whom", "Bring somebody who should see this too."),
            ("call", "See you {when}, at {name}."),
        ),
        "nl": (
            ("hook", "Houd deze datum vrij: {when}."),
            ("turn", "Je bent uitgenodigd{event} {name}."),
            ("does", "{does}"),
            ("offer", "{offer}."),
            ("visit", "Waar? {where}."),
            ("whom", "Neem iemand mee die dit ook moet zien."),
            ("call", "Tot {when}, bij {name}."),
        ),
    },
    "announcement": {
        "en": (
            ("hook", "Something changes {when}."),
            ("turn", "It is about {name}."),
            ("does", "{does}"),
            ("offer", "{offer}."),
            ("visit", "You find it {where}."),
            ("whom", "Tell somebody who wants to know this."),
            ("call", "So remember: {when}, {name}."),
        ),
        "nl": (
            ("hook", "Er verandert iets, {when}."),
            ("turn", "Het gaat om {name}."),
            ("does", "{does}"),
            ("offer", "{offer}."),
            ("visit", "Je vindt het {where}."),
            ("whom", "Vertel het aan iemand die dit wil weten."),
            ("call", "Dus onthoud: {when}, {name}."),
        ),
    },
}
#: Then there is nothing to visit.
_COMES_TO_YOU = re.compile(
    r"\b(?:your home|online|at home|aan huis|thuis|walk\w*)\b", re.IGNORECASE
)
_OPENING = re.compile(r"\b(?:opening|opent|opens)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Line:
    part: str
    text: str
    shows: Shows
    #: The same for real pictures, in words that find something.
    wish: str = ""


@dataclass(frozen=True)
class Ad:
    shape: str
    title: str
    lines: list[Line]


def trade_of(prompt: str) -> Trade | None:
    """The one that most words of the prompt are about."""
    found = [(len(re.findall(rf"\b(?:{t.words})\b", prompt, re.IGNORECASE)), t) for t in TRADES]
    count, trade = max(found, key=lambda pair: pair[0])
    return trade if count else None


def scenes_of(trade: Trade | None) -> ad_scenes.Seen:
    return ad_scenes.SEEN[TRADES.index(trade)] if trade else ad_scenes.ANY


def write(
    kind: Kind,
    facts: Facts,
    prompt: str,
    language: Tongue,
    *,
    words: int,
    seed: str,
    used: Collection[str] = (),
) -> Ad:
    rng = random.Random(seed)  # noqa: S311 - variety, not a secret
    trade = trade_of(prompt)
    if kind != "ad":
        shape: str = kind
        lines = _event(kind, facts, prompt, language)
    else:
        shapes = list(SHAPES)
        rng.shuffle(shapes)
        recent = list(used)
        written = {name: _lines(SHAPES[name], facts, trade, language, rng) for name in shapes}

        def fit(name: str) -> tuple[int, int]:
            length = sum(len(text.split()) for _, text in written[name])
            return recent.count(name), max(0, abs(length - words) - 8)

        shape = min(shapes, key=fit)
        lines = written[shape]
    titles = {
        "en": {
            "ad": f"Have you heard of {facts.name}?",
            "invitation": f"You are invited: {facts.name}",
        },
        "nl": {
            "ad": f"Ken jij {facts.name} al?",
            "invitation": f"Je bent uitgenodigd: {facts.name}",
        },
    }[language]
    seen = scenes_of(trade) if kind == "ad" else ad_scenes.EVENT
    wishes = ad_scenes.wishes_for([part for part, _ in lines], seen)
    return Ad(
        shape,
        titles.get(kind, facts.name)[:60],
        [
            Line(part, text, _shows(part, trade, facts), wish)
            for (part, text), wish in zip(lines, wishes, strict=True)
        ],
    )


def _lines(
    parts: Sequence[str],
    facts: Facts,
    trade: Trade | None,
    language: Tongue,
    rng: random.Random,
) -> list[tuple[str, str]]:
    given = facts.model_dump()
    general = _ANY_SKILL if facts.skill else _ANY
    found: list[tuple[str, str]] = []
    for part in parts:
        if part == "hook":
            line = rng.choice(trade.hooks[language]) if trade else general[language][0]
        elif part == "cost":
            line = rng.choice(trade.costs[language]) if trade else general[language][1]
        elif part == "does":
            # "Learn" says the same, but to the viewer.
            line = "" if facts.skill else _does(facts, language)
        elif part == "result" and language == "nl" and facts.result:
            line = f"Zo kun je {re.sub(r'\bte ', '', facts.result)}."
        elif part == "offer":
            line = _offer(facts, language)
        elif part == "call":
            way = (
                ("phone" if facts.contact[:1] in "+0123456789" else "web")
                if facts.contact
                else "works"
                if facts.where and _COMES_TO_YOU.search(f"{facts.does} {facts.we}")
                else "visit"
                if facts.where
                else "call"
            )
            line = rng.choice(_LINES[language][way])
        else:
            line = rng.choice(_LINES[language][part])
        needed = re.findall(r"\{(\w+)\}", line)
        if line and all(given[name] for name in needed):
            found.append((part, _sentence(_fill(line, given))))
    # Every fact that the user gave has to be in it, whatever the shape.
    whole = " ".join(text for _, text in found)
    for part, fact in (("whom", facts.audience), ("proof", facts.proof), ("offer", facts.offer)):
        # All of these words, because "day" alone is not "people who work all day".
        if fact and not _holds(whole, fact, share=1):
            line = _offer(facts, language) if part == "offer" else _LINES[language][part][0]
            found.insert(-1, (part, _sentence(_fill(line, given))))
    for part, fact in (("offer", facts.when), ("visit", facts.where)):
        if fact and not _holds(whole, fact):
            found.insert(-1, (part, _sentence(fact)))
    return found


def _event(kind: Kind, facts: Facts, prompt: str, language: Tongue) -> list[tuple[str, str]]:
    opening = {"en": " to the opening of", "nl": " voor de opening van"}[language]
    event = opening if _OPENING.search(prompt) else {"en": " to", "nl": " voor"}[language]
    given = {
        **facts.model_dump(),
        "event": event,
        "does": _does(facts, language),
        "offer": _offer(facts, language).rstrip("."),
        "when": re.sub(r"^(?:on|op) ", "", facts.when) if kind == "invitation" else facts.when,
    }
    return [
        (part, _sentence(_fill(line, given)))
        for part, line in _EVENTS[kind][language]
        if all(given[name] for name in re.findall(r"\{(\w+)\}", line))
    ]


def _fill(line: str, given: dict[str, str]) -> str:
    # By replacing, because a name can hold anything.
    return re.sub(r"\{(\w+)\}", lambda match: given[match[1]], line)


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    text = re.sub(r"(?<=[.!?] )[a-z]", lambda match: match[0].upper(), text)
    return re.sub(r"([.!?])\.+$", r"\1", text if text[-1:] in ".!?" else f"{text}.")


def _does(facts: Facts, language: Tongue) -> str:
    if facts.we:
        if language == "en":
            return f"At {facts.name} we {facts.we}."
        verb, _, rest = facts.we.partition(" ")
        return f"Bij {facts.name} {verb} we {rest}."
    return f"{facts.name} {facts.does}." if facts.does else ""


def _offer(facts: Facts, language: Tongue) -> str:
    """ "First check is free" becomes "Your first check is free"."""
    offer = facts.offer
    if not offer:
        return ""
    if re.match(r"(?:first|eerste)\b", offer, re.IGNORECASE):
        offer = f"{'Your' if language == 'en' else 'Je'} {offer[:1].lower()}{offer[1:]}"
        if not re.search(r"\b(?:is|zijn|are)\b", offer):
            free = r"\s(free|gratis)$"
            offer = re.sub(free, r" is \1", offer, flags=re.IGNORECASE)
    elif re.match(r"\d", offer):
        offer = f"{'Now' if language == 'en' else 'Nu'} {offer}"
    return f"{offer}."


def _shows(part: str, trade: Trade | None, facts: Facts) -> Shows:
    """The name on a sign, and a person who is stuck before it and glad after it."""
    place = trade.place if trade else "town"
    thing = trade.thing if trade else "phone"
    sign = {"kind": "sign", "colour": "yellow", "word": facts.name[:24]}
    scenes: dict[str, dict[str, object]] = {
        "hook": {"things": [{"kind": thing, "colour": "grey"}], "action": "looks"},
        "familiar": {"who": "two", "action": "talks"},
        "cost": {"things": [{"kind": thing, "colour": "grey"}], "action": "sits_sad"},
        "otherwise": {"action": "turns", "things": [{"kind": "light", "colour": "yellow"}]},
        "turn": {"things": [sign], "action": "points"},
        "whom-first": {"things": [sign], "who": "group", "action": "stands"},
        "does": {"things": [sign], "action": "talks", "who": "two"},
        "learn": {
            "things": [{"kind": "camera" if thing == "photo" else "light", "colour": "blue"}],
            "action": "picks_up" if thing == "photo" else "points",
        },
        "result": {"things": [{"kind": thing, "colour": "orange"}], "action": "cheers"},
        "whom": {"who": "group", "action": "cheers"},
        "proof": {"things": [{"kind": "trophy", "colour": "gold"}], "action": "stands"},
        "offer": {"things": [{"kind": "gift", "colour": "pink"}], "action": "cheers"},
        "visit": {"things": [{"kind": "door", "colour": "blue"}], "action": "walks"},
        "call": {"things": [sign], "action": "cheers", "who": "group"},
    }
    return Shows.model_validate({"place": place, "time": "day", **scenes[part]})


# --------------------------------------------------------------------------
# Is what a model wrote an ad for this company?
# --------------------------------------------------------------------------

_ACTS = re.compile(
    r"\b(?:look (?:it )?up|"
    r"visit|call|go to|come|book|try|start|order|find|join|sign up|discover|get|"
    r"follow|ask|bezoek|bel|ga naar|kom|boek|probeer|begin|bestel|zoek|vind|meld|ontdek|haal|"
    r"volg|vraag|maak een afspraak)\b",
    re.IGNORECASE,
)
_EMPTY = re.compile(
    r"\b(?:that's when things get|look no further|take (?:it|your \w+) to the next level|"
    r"the possibilities are endless|we (?:really )?care about you|for anyone (?:wanting|who wants)|"
    r"unlock your|game.?changer|quality you can trust|de mogelijkheden zijn eindeloos|"
    r"naar een hoger niveau|kwaliteit staat voorop|voor ieder wat wils|u bent bij ons)\b",
    re.IGNORECASE,
)
_CLAIMS = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:%|percent|procent|customers|klanten|stars|sterren)|[€$£]\s?\d|"
    r"\b(?:best|number one|nummer één|beste) (?:in|of|van)\b|\bguarantee\w*|\bgaranti\w*",
    re.IGNORECASE,
)


def faults(texts: Sequence[str], facts: Facts, prompt: str) -> str | None:
    """Why it is no good ad, in words for the AI."""
    whole, last = " ".join(texts), " ".join(texts[-2:])
    if facts.name:
        if whole.count(facts.name) < 2:
            return f"the name {facts.name} has to be in it twice, written exactly like that"
        if facts.name not in last:
            return f"the name {facts.name} has to be at the end as well"
    if not _ACTS.search(last):
        return "the end does not say what the viewer has to do"
    for given in (facts.offer, facts.contact, facts.when, facts.where):
        if given and not _holds(whole, given):
            return f"this fact is missing: {given}"
    about = f"{facts.does} {facts.we}"
    if about.strip() and not _holds(whole, about, share=0.34):
        return f"it does not say what the company does: {about.strip()}"
    if match := _EMPTY.search(whole):
        return f"this says nothing: {match.group()}"
    for match in _CLAIMS.finditer(whole):
        if match.group().lower() not in prompt.lower():
            return f"the user did not say this: {match.group()}"
    return None


def _holds(text: str, fact: str, *, share: float = 0.6) -> bool:
    words = {word[:5] for word in re.findall(r"[^\W_]{3,}", fact.lower())}
    there = {word[:5] for word in re.findall(r"[^\W_]{3,}", text.lower())}
    return not words or len(words & there) >= share * len(words)
