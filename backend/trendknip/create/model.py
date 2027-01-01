"""What a creation consists of. The shapes are explained in docs/API.md."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from ..db.models import new_id, utcnow
from .facts import Facts, Kind
from .look import MAX_CHARACTERS, Character, Look, Part
from .shows import Shows

Language = Literal["en", "nl"]
CreationStatus = Literal["working", "asks", "done", "cancelled"]
VideoStatus = Literal["waiting", "working", "needs_voice", "done", "failed", "cancelled"]
Tone = Literal["", "funny", "scary", "exciting", "sad", "calm"]
Step = Literal["", "story", "voice", "pictures", "video"]

MAX_VIDEOS = 10
MIN_SECONDS, MAX_SECONDS = 15, 90
#: An ad is over before people skip it.
AD_SECONDS = 25
DEFAULT_SECONDS = 35
MAX_SCENES = 20
MAX_SCENE_TEXT = 300
MAX_PROMPT = 20_000

#: Real pictures, or the figures of the app. Empty: the prompt does not say.
Style = Literal["", "realistic", "drawn"]

#: The source of pictures that always works.
DRAWN = "drawn"


class Plan(Part):
    """What the app understood of a prompt."""

    subject: str = Field(max_length=MAX_PROMPT)
    count: int = Field(default=1, ge=1, le=MAX_VIDEOS)
    seconds: int = Field(default=DEFAULT_SECONDS, ge=MIN_SECONDS, le=MAX_SECONDS)
    language: Language = "en"
    different: bool = True
    tone: Tone = ""
    #: A text in the prompt that has to be used as it is.
    story: str | None = Field(default=None, max_length=20_000)
    kind: Kind = "story"
    #: Of an ad, invitation, or announcement: what the user said about it.
    facts: Facts | None = None
    style: Style = ""
    #: What the prompt itself named. The rest is a default.
    said: list[Literal["count", "seconds", "language"]] = []


class ComputerVoice(Part):
    kind: Literal["computer"] = "computer"
    #: Empty for the first voice of the language.
    id: str = Field(default="", max_length=200)
    #: Only for showing.
    name: str = Field(default="", max_length=80)
    speed: float = Field(default=1.0, ge=0.8, le=1.3)


class OwnVoice(Part):
    kind: Literal["own"]


AnyVoice = Annotated[ComputerVoice | OwnVoice, Field(discriminator="kind")]


class Options(Part):
    voice: AnyVoice = Field(default_factory=ComputerVoice)
    #: Sources that may be used, the most wanted first.
    pictures: list[str] = Field(default=[DRAWN], max_length=10)
    sound: Literal["none", "soft"] = "none"
    #: None: the app chooses, another one for every video.
    look: Look | None = None
    #: The first one is the main character. Empty: the app chooses.
    characters: list[Character] = Field(default=[], max_length=MAX_CHARACTERS)
    #: Ids of what the look was made from.
    inspirations: list[str] = Field(default=[], max_length=10)


class Picture(Part):
    #: Which source gave it, and what that source knows it by.
    source: str = Field(max_length=40)
    ref: str = Field(max_length=500)
    kind: Literal["image", "video"]
    #: For a video: where the used part starts.
    from_s: float = Field(default=0.0, ge=0)
    #: Maker and link, when the terms of the source ask for it.
    credit: str = Field(default="", max_length=500)
    #: By the user, so it stays when the story changes.
    chosen: bool = False
    #: Made by an AI, which YouTube wants to know. Follows from the source.
    synthetic: bool = False
    #: Full path, once the source has delivered it. Outside the folder of the video it is
    #: the user's own file or a shared copy: only for reading, and it can disappear.
    file: str = ""
    #: On a title card: why there is no real picture.
    error_code: str = ""


class Scene(Part):
    id: str = Field(default_factory=new_id)
    #: What is said.
    text: str = Field(min_length=1, max_length=MAX_SCENE_TEXT)
    #: What the picture should show, in English.
    wish: str = Field(default="", max_length=300)
    #: Clean text over the picture, at most two lines: the name in an ad.
    title: str = Field(default="", max_length=120)
    #: What the app draws. None: it has to follow from the text.
    shows: Shows | None = None
    picture: Picture | None = None
    #: In the finished video.
    start_s: float | None = None
    end_s: float | None = None


class Story(Part):
    title: str = ""
    description: str = ""
    hashtags: list[str] = []
    #: What the app compares the videos of one prompt by.
    hero: str = ""
    place: str = ""
    ending: str = ""
    #: The one of the app that it was told by, so the next videos get another.
    plot: str = ""
    #: It says that something is true, and a small model can be wrong.
    to_check: bool = False
    #: Written or changed by the user, so the app does not write it again by itself.
    own: bool = False
    scenes: list[Scene] = Field(min_length=1, max_length=MAX_SCENES)

    @property
    def text(self) -> str:
        return " ".join(scene.text for scene in self.scenes)


class CostItem(Part):
    source: str
    count: int
    unit: Literal["pictures", "characters"] = "pictures"
    amount: float


class Cost(Part):
    currency: str
    amount: float
    #: False when it is an estimate.
    exact: bool = False
    items: list[CostItem] = []


class Video(BaseModel):
    id: str = Field(default_factory=new_id)
    creation_id: str
    position: int
    status: VideoStatus = "waiting"
    step: Step = ""
    step_done: int = 0
    step_of: int = 0
    error_code: str | None = None
    #: Changed since it was made.
    outdated: bool = False
    story: Story | None = None
    clip_id: str | None = None
    #: What the next story has to do differently, in the words of the user.
    wish: str = ""
    #: None is that of the creation. ``voice_before`` is what an undo goes back to.
    voice: AnyVoice | None = None
    voice_before: AnyVoice | None = None


class Creation(BaseModel):
    id: str = Field(default_factory=new_id)
    prompt: str
    plan: Plan
    options: Options = Field(default_factory=Options)
    status: CreationStatus = "working"
    cost: Cost | None = None
    #: Per source, how many paid pictures or characters the user agreed to and are not used yet.
    allowed: dict[str, int] = {}
    job_id: str | None = None
    created_at: str = Field(default_factory=utcnow)
    videos: list[Video] = []
