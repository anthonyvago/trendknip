"""Stand-ins for making videos from a prompt: an AI, pictures of one colour, and a robot."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

import robot_voice
from media_files import run_ffmpeg

from trendknip import config
from trendknip.create.model import Cost, Picture
from trendknip.create.pictures.base import Fetch, PictureError, SourceState, Wish
from trendknip.pipeline import ffmpeg
from trendknip.providers.ollama_provider import OllamaProvider

NAMES = ("Lina", "Tom", "Ada", "Finn", "Ruth", "Omar", "Ivy", "Hugo", "Nora", "Wes", "Zoe", "Bo")
SUBJECTS = (
    "lantern harbour captain",
    "orchard ladder squirrel",
    "library staircase whisper",
    "railway whistle carriage",
    "bakery flour sunrise",
    "desert compass caravan",
    "violin concert curtain",
    "glacier penguin sledge",
    "circus elephant balloon",
    "submarine periscope octopus",
    "windmill thunder meadow",
    "volcano telescope island",
)


def story(number: int, *, sentences: int = 7) -> dict[str, Any]:
    """Another story for each number, which passes every check for a video of 20 seconds."""
    name, words = NAMES[number % len(NAMES)], SUBJECTS[number % len(SUBJECTS)].split()
    # Only the names and the subject are longer than four letters: those make a story
    # another one, see stories._telling.
    lines = [
        f"{name} saw the {words[0]} move in the dark.",
        f"No one near the {words[1]} knew what it was.",
        f"So {name} hid by the {words[2]} and did not move.",
        f"Late that same day the {words[0]} came back.",
        f"It went to the old {words[1]} and sat down.",
        f"Then {name} saw a tiny {words[2]} with a note on it.",
        "It said: I was here all the time.",
    ]
    return {
        "hero": f"{name}, very curious",
        "place": f"Near the {words[1]}",
        "ending": f"The {words[0]} only wanted a {words[2]}",
        "title": f"The {words[0]} that came back",
        "scenes": [
            {
                "text": line,
                "shows": {
                    **{"place": "hills", "who": "one", "action": "looks", "time": "night"},
                    **{"shot": "wide", "things": [{"kind": "light", "colour": "gold"}]},
                },
                "picture": f"{name} looks at a light on a hill",
            }
            for line in lines[:sentences]
        ],
        "description": f"What did the {words[0]} say?",
        "hashtags": ["mystery"],
    }


class FakeWriter(OllamaProvider):
    name = "large"  # so it is not asked in steps, see stories.write

    def __init__(self) -> None:
        super().__init__("klein", base_url="http://127.0.0.1:9")
        self.questions: list[str] = []
        self.answer: Callable[[int], dict[str, Any]] = story
        #: Called before each answer, to wait or to fail.
        self.before: Callable[[], None] = lambda: None

    async def _complete(self, system: str, user: str, schema: Any = None, images: Any = ()) -> str:
        assert schema
        self.questions.append(user)
        self.before()
        return json.dumps(self.answer(len(self.questions) - 1))


class FakePictures:
    kind: Literal["image", "video", "both"] = "video"

    def __init__(self, name: str = "drawn", *, costs: bool = False, synthetic: bool = False):
        self.id = name
        self._state = SourceState(ready=True, costs=costs, synthetic=synthetic)
        self.wishes: list[Wish] = []
        self.fails: PictureError | None = None
        #: What a paid service would write on the bill.
        self.requests = 0
        #: The second request waits for this.
        self.wait: threading.Event | None = None
        self._found = 0

    def state(self) -> SourceState:
        return self._state

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return Cost(currency="USD", amount=0.1 * len(wishes)) if self._state.costs else None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        self._found += 1
        return Picture(source=self.id, ref=str(self._found), kind="video")

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        self.requests += 1
        if self.wait and self.requests == 2:
            self.wait.wait(20)
            if to.cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
        if self.fails:
            raise self.fails
        self.wishes.append(wish)
        colour = f"0x{(int(picture.ref) * 0x3F1D7 + 0x202020) % 0xFFFFFF:06x}"
        file = to.folder / f"{to.name}.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", f"color={colour}:s=270x480:r=30:d={wish.duration_s}"),
            *("-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(file)),
        )
        return file


def install(patch: Any, *pictures: FakePictures) -> tuple[FakeWriter, robot_voice.Robot]:
    """``patch`` is ``monkeypatch``."""

    def choose_ai(settings: config.Settings) -> config.Settings:
        settings.active_provider = "ollama"
        settings.providers["ollama"].model = "klein"
        return settings

    config.update(choose_ai)
    writer = FakeWriter()
    found = {source.id: source for source in pictures or (FakePictures(),)}
    patch.setattr("trendknip.create.maker.build_provider", lambda *_: writer)
    patch.setattr("trendknip.create.maker.sources", lambda: found)
    patch.setattr("trendknip.api.create.sources", lambda: found)
    return writer, robot_voice.use(patch)
