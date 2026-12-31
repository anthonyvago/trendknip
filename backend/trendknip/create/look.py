"""How the videos of a creation look, and who is in them (SPECIFICATION.md, 8.9).

Only words from fixed lists and colours that the drawn scenes can use. A look never holds a
picture or a text of the example it was made from. The shapes are explained in docs/API.md.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..db.models import new_id

Colour = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]

Light = Literal["day", "evening", "night"]
Weather = Literal["clear", "rain", "snow"]
Mood = Literal["calm", "happy", "tense", "sad", "mysterious", "exciting"]
#: The kinds of places that the app can draw.
Place = Literal["course", "town", "street", "forest", "hills", "room", "corridor", "sea", "space"]
Height = Literal["low", "normal", "high"]
Distance = Literal["near", "normal", "far"]
CaptionPlace = Literal["top", "middle", "bottom"]
Tone = Literal["funny", "scary", "warm", "epic", "calm", "factual"]

Head = Literal["none", "short", "long", "curly", "ponytail", "cap", "beanie", "hood"]
Face = Literal["plain", "smile", "glasses", "freckles"]

MAX_CHARACTERS = 4
MAX_PLACES = 4
MAX_ACCENTS = 6
MAX_WORDS = 300


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Character(Part):
    """A figure. Generic on purpose: nobody else's character fits in these fields."""

    id: str = Field(default_factory=new_id, max_length=40)
    #: What the user calls it. Never read from an example.
    name: str = Field(default="", max_length=40)
    skin: Colour = "#e0ac7e"
    #: The hair, or what is worn over it.
    head: Head = "short"
    hair_colour: Colour = "#5a3825"
    face: Face = "smile"
    jacket: Colour = "#4d9de0"
    trousers: Colour = "#22264a"
    shoes: Colour = "#fafafa"
    #: None for no backpack.
    bag: Colour | None = None
    size: float = Field(default=1.0, ge=0.8, le=1.15)


class Palette(Part):
    #: High up, and near the horizon. Indoors the walls.
    sky: Colour
    horizon: Colour
    ground: Colour
    #: The sun, lamps, and windows.
    light: Colour
    #: For clothes, roofs, blocks, and signs, the most important first.
    accents: list[Colour] = Field(min_length=1, max_length=MAX_ACCENTS)


class Camera(Part):
    height: Height = "normal"
    distance: Distance = "normal"
    #: How fast everything moves.
    pace: float = Field(default=1.0, ge=0.6, le=1.6)


class Look(Part):
    id: str = Field(default_factory=new_id, max_length=40)
    name: str = Field(default="", max_length=60)
    palette: Palette
    light: Light = "day"
    weather: Weather = "clear"
    mood: Mood = "calm"
    #: The most fitting first. Empty: whatever the story asks for.
    places: list[Place] = Field(default=[], max_length=MAX_PLACES)
    camera: Camera = Field(default_factory=Camera)
    #: How long a picture stays, in seconds. None: as the story needs it.
    shot_s: float | None = Field(default=None, ge=1, le=15)
    #: None: as in the settings.
    captions: CaptionPlace | None = None
    #: For the AI that writes the stories.
    tone: Tone | None = None
    #: The look in one English sentence, for an AI that makes pictures.
    words: str = Field(default="", max_length=MAX_WORDS)
