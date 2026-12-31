"""Lines of stories, and the drawing that a person expects with them.

Written down before the rules were tried on them. Each has what is spoken, the wish of the
writer (or nothing, for a story the user typed), and the place, things, people, and action
a person would draw. Several answers can be right; None means that it does not matter.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    spoken: str
    wish: str
    place: str | None
    things: tuple[str, ...]
    who: str
    action: str


LINES = (
    Line(
        "Every player ran past the small green door.",
        "players running past a small green door on an obby",
        "course",
        ("door",),
        "group",
        "runs",
    ),
    Line(
        "Leo stopped.",
        "Leo stops at a small green door beside the course",
        "course",
        ("door",),
        "one",
        "stops",
    ),
    Line(
        "On the door hung a sign: 'NOT YET'.",
        "a boy with a backpack stands before a sign",
        None,
        ("sign",),
        "one",
        "stands|looks",
    ),
    Line(
        "That night he came back to the tower.",
        "a tower of blocks at night, dark windows",
        "tower",
        (),
        "one|nobody",
        "walks|stands|climbs",
    ),
    Line(
        "He climbed for an hour.",
        "a boy climbs a high tower of blocks",
        "tower",
        (),
        "one",
        "climbs",
    ),
    Line(
        "At the top, he found a golden key.",
        "a golden key on top of the tower",
        "tower",
        ("key",),
        "one",
        "looks|picks_up",
    ),
    Line(
        "He opened the door, and it was full of light.",
        "the green door opens",
        None,
        ("door",),
        "one",
        "opens",
    ),
    Line(
        "Behind it lay a long, dark corridor.",
        "a long dark corridor",
        "corridor",
        (),
        "one|nobody",
        "stands|walks|looks",
    ),
    Line(
        "Someone was sitting there, crying.",
        "a sad figure sits in the corridor",
        "corridor",
        (),
        "one",
        "sits_sad",
    ),
    Line(
        '"Who are you?" Leo whispered.',
        "two characters whisper in the corridor",
        "corridor",
        (),
        "two",
        "talks",
    ),
    Line("Mia jumped over the gap and nearly fell.", "", None, ("gap",), "one", "jumps|falls"),
    Line(
        "Everyone cheered when she reached the finish.", "", "course", ("flag",), "group", "cheers"
    ),
    Line(
        "The next morning there was a letter on her desk.",
        "",
        "room",
        ("letter",),
        "one",
        "stands|looks",
    ),
    Line(
        "Sam pushed the red button, and nothing happened.",
        "a red button in a room",
        "room",
        ("button",),
        "one",
        "stands|looks|points",
    ),
    Line(
        "Then his phone lit up.",
        "a phone lights up on the bed at night",
        "room",
        ("phone",),
        "one",
        "stands|looks",
    ),
    Line("Ze renden door het bos.", "", "forest", (), "group|two", "runs"),
    Line(
        "Onder de boom stond een oude kist.",
        "an old chest under a tree in the forest",
        "forest",
        ("chest",),
        "one",
        "stands|looks|stops",
    ),
    Line("Tom viel in het gat en niemand zag het.", "", None, ("gap",), "one", "falls"),
    Line(
        "They walked along the beach until it was dark.",
        "two friends walk along the beach in the evening",
        "beach",
        (),
        "two",
        "walks",
    ),
    Line(
        "A rocket was waiting behind the house.",
        "a small rocket behind a house in the village",
        "town|space",
        (),
        "one|nobody",
        "stands|looks|stops",
    ),
    # A second set, written after the rules were changed for the first one.
    Line(
        "Nora had one rule: never touch the clock.",
        "a girl looks at a big clock in a dark hallway",
        "corridor",
        ("clock",),
        "one",
        "looks|stands",
    ),
    Line(
        "But the hallway was empty.", "an empty school hallway", "corridor", (), "nobody", "stands"
    ),
    Line(
        "Finn grabbed the crown and ran.",
        "a boy grabs a golden crown in a castle",
        "tower|corridor",
        ("crown",),
        "one",
        "picks_up|runs",
    ),
    Line(
        "The two brothers did not say a word.",
        "two boys stand in front of a house",
        "town",
        (),
        "two",
        "stands",
    ),
    Line(
        "Suddenly the lamp went out.",
        "a street lamp at night",
        "street",
        ("light",),
        "one|nobody",
        "stands|looks|walks",
    ),
    Line("He turned around. The door was gone.", "", None, ("door",), "one", "turns"),
    Line(
        "Ze pakte de sleutel en opende de kist.",
        "",
        None,
        ("key", "chest"),
        "one",
        "picks_up|opens",
    ),
    Line(
        "Waarom stond er een portaal in zijn kamer?",
        "a purple portal in a bedroom",
        "room",
        ("portal",),
        "one",
        "stands|looks",
    ),
    Line(
        "The last player on the server was already waiting.",
        "a lonely player stands on an obby platform",
        "course",
        (),
        "one",
        "stands",
    ),
    Line("Ben counted the money three times.", "", None, ("coins",), "one", "stands|looks"),
)
