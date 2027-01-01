"""What is drawn in one scene, in words from fixed lists.

Whoever writes the story chooses from these, so the picture shows what is said. Free words
(``Scene.wish``) stay for sources that understand them, such as stock pictures.
"""

from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import Field

from .look import Part

# fmt: off
Place = Literal[
    "course", "tower", "town", "room", "corridor", "street", "forest", "hills", "beach",
    "sea", "space", "cave", "library", "window", "map", "plain",
]
Kind = Literal[
    "door", "sign", "chest", "key", "coins", "trophy", "phone", "letter", "gift", "heart",
    "button", "light", "flag", "portal", "clock", "crown", "wall", "gap", "fire",
    # "block" is for whatever has no drawing: it glows, so it is clearly special.
    "crystal", "creature", "robot", "shelf", "bear", "block", "photo", "camera",
]
ThingColour = Literal[
    "red", "orange", "yellow", "gold", "green", "blue", "purple", "pink", "brown", "black",
    "white", "grey",
]
Who = Literal["nobody", "one", "two", "group"]
Action = Literal[
    "stands", "walks", "runs", "jumps", "climbs", "stops", "turns", "looks", "talks",
    "points", "picks_up", "opens", "falls", "cheers", "sits_sad",
]
# fmt: on
Time = Literal["day", "evening", "night"]
Shot = Literal["wide", "close", "behind", "low"]

MAX_THINGS = 2
MAX_WORD = 24


class Thing(Part):
    kind: Kind
    colour: ThingColour | None = None
    #: Only for a sign.
    word: str = Field(default="", max_length=MAX_WORD)


class Shows(Part):
    place: Place
    #: The first is what the scene is about.
    things: list[Thing] = Field(default=[], max_length=MAX_THINGS)
    #: "one" is the main character.
    who: Who = "one"
    action: Action = "stands"
    time: Time | None = None
    #: None: the app chooses, and cuts once in a longer scene.
    shot: Shot | None = None


def _one_of(words: Any) -> dict[str, Any]:
    return {"type": "string", "enum": list(get_args(words))}


#: For the schema that an AI has to answer in. Every field is asked, because not every
#: service allows one to be left out.
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "place": _one_of(Place),
        "who": _one_of(Who),
        "action": _one_of(Action),
        "things": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": _one_of(Kind),
                    "colour": _one_of(ThingColour),
                    "word": {"type": "string"},
                },
                "required": ["kind", "colour", "word"],
                "additionalProperties": False,
            },
        },
        "time": _one_of(Time),
        "shot": _one_of(Shot),
    },
    "required": ["place", "who", "action", "things", "time", "shot"],
    "additionalProperties": False,
}


def read(given: Any) -> Shows | None:
    """Of an answer. What is not in the lists is left out; without a place it is None."""
    if not isinstance(given, dict) or given.get("place") not in get_args(Place):
        return None
    lists = {"place": Place, "who": Who, "action": Action, "time": Time, "shot": Shot}
    known = {name: given[name] for name, words in lists.items() if _is_in(given.get(name), words)}
    things = given.get("things")
    return Shows(
        **known,
        things=[
            Thing(
                kind=item["kind"],
                colour=item["colour"] if _is_in(item.get("colour"), ThingColour) else None,
                word=str(item.get("word") or "")[:MAX_WORD] if item["kind"] == "sign" else "",
            )
            for item in (things if isinstance(things, list) else [])
            if isinstance(item, dict) and _is_in(item.get("kind"), Kind)
        ][:MAX_THINGS],
    )


def _is_in(value: Any, words: Any) -> bool:
    return isinstance(value, str) and value in get_args(words)
