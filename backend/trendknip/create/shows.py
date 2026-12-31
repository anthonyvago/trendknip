"""What one scene shows, in words from fixed lists that the app can draw.

The writer of the stories fills this in with a fixed choice in its answer. Without it the
app reads the same from the words of the wish (pictures/drawing/choice.py).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Place = Literal[
    "course", "tower", "town", "room", "corridor", "street", "forest", "hills", "beach", "sea",
    "space", "window", "map", "plain",
]  # fmt: skip
ThingKind = Literal[
    "door", "sign", "chest", "key", "coins", "trophy", "phone", "letter", "gift", "heart",
    "button", "light", "flag", "portal", "clock", "crown", "wall", "gap", "fire",
]  # fmt: skip
ColourName = Literal[
    "red", "orange", "yellow", "gold", "green", "blue", "purple", "pink", "brown", "black",
    "white", "grey",
]  # fmt: skip
Who = Literal["nobody", "one", "two", "group"]
Action = Literal[
    "stands", "walks", "runs", "jumps", "climbs", "stops", "turns", "looks", "talks", "points",
    "picks_up", "opens", "falls", "cheers", "sits_sad",
]  # fmt: skip
Time = Literal["day", "evening", "night"]
Shot = Literal["wide", "close", "behind", "low"]

MAX_WORD = 10


class ThingShown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ThingKind
    colour: ColourName | None = None
    #: On a sign or above a door. Letters, digits, and a few marks.
    word: str = Field(default="", max_length=MAX_WORD, pattern=r"^[\w !?&.'-]*$")


class Shows(BaseModel):
    model_config = ConfigDict(extra="forbid")

    place: Place
    #: What stands there. The first one is what the scene is about.
    things: list[ThingShown] = Field(default=[], max_length=2)
    #: "one" is the main character.
    who: Who = "one"
    action: Action = "stands"
    #: None: as the look or the mood has it.
    time: Time | None = None
    #: None: the app chooses, and changes it in a longer scene.
    shot: Shot | None = None
