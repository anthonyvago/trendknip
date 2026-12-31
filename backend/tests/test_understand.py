"""What a prompt asks for. The examples are how people type and dictate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trendknip.create.understand import language_of, understand

PROMPTS = json.loads((Path(__file__).parent / "data" / "prompts.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", PROMPTS, ids=lambda case: case[0][:40])
def test_prompts(case: list) -> None:
    prompt, count, seconds, language, subject, *tone = case

    plan = understand(prompt)

    assert (plan.count, plan.seconds, plan.language) == (count, seconds, language)
    assert plan.tone == (tone[0] if tone else "")
    assert plan.story is None
    # Loosely: it is only for on the screen.
    assert subject.lower() in plan.subject.lower()
    assert "vira" not in plan.subject.lower()
    assert len(plan.subject.split()) <= len(subject.split()) + 4


STORY = (
    "Tom found a red button under his bed. He pressed it once and the lights went out. He "
    "pressed it twice and it started to snow. For 3 videos long nothing happened."
)


@pytest.mark.parametrize(
    ("before", "seconds", "language"),
    [
        ("Make a video of 25 seconds with this story: ", 25, "en"),
        ("gebruik deze tekst:\n", 35, "en"),
        ("Use my own story in Dutch:\n\n", 35, "nl"),
    ],
)
def test_a_given_story_is_kept_word_for_word(before: str, seconds: int, language: str) -> None:
    plan = understand(before + STORY)

    assert plan.story == STORY
    assert (plan.count, plan.seconds, plan.language) == (1, seconds, language)


def test_the_idea_of_a_story_is_not_a_given_story() -> None:
    assert understand("make this story: a boy finds a dog").story is None


@pytest.mark.parametrize("prompt", ["", "   ", "!!!", "5", "video", "a" * 5000, "\u202e\x00"])
def test_odd_prompts(prompt: str) -> None:
    understand(prompt)


def test_languages() -> None:
    assert language_of("Lina vond een deur die op geen kaart stond.") == "nl"
    assert language_of("Lina found a door that was not on any map.") == "en"
    assert language_of("Roblox") is None
