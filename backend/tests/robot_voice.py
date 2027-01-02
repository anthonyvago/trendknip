"""A voice for tests: espeak-ng, or else that of the system. Never part of the app."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
import spoken

from trendknip.create.model import Language
from trendknip.create.voices import registry
from trendknip.create.voices.base import Voice


class Robot:
    id = "robot"
    languages: tuple[Language, ...] = ("en", "nl")

    def __init__(self) -> None:
        self.said: list[str] = []

    def voices(self) -> list[Voice]:
        return [Voice(f"robot:{language}", "Robot", language) for language in self.languages]

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        self.said.append(text)
        if not shutil.which("espeak-ng"):
            spoken.say(text, target)
            return
        name = {"en": "en-us", "nl": "nl"}[voice.language]
        subprocess.run(
            ["espeak-ng", "-v", name, "-s", "165", "-w", str(target), "--", text], check=True
        )


def use(monkeypatch: pytest.MonkeyPatch) -> Robot:
    robot = Robot()
    monkeypatch.setattr(registry, "ENGINES", [robot])

    def recommended(language: Language, *_: object, **__: object) -> Voice:
        return next(voice for voice in robot.voices() if voice.language == language)

    for place in ("trendknip.create.maker", "trendknip.api.create"):
        monkeypatch.setattr(f"{place}.recommended", recommended)
    return robot
