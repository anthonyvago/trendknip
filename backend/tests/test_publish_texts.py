"""Suggested texts, without AI."""

from __future__ import annotations

from typing import Any

import pytest

from trendknip.publish.providers import PROVIDERS, text_length
from trendknip.publish.texts import Suggestion, shorten, suggest

BY = "Bron: Kanaal, CC BY"


def make(provider: str, **values: Any) -> Suggestion:
    defaults = {
        "title": "Waarom vertrouwen verkoopt",
        "description": "Niemand koopt van een vreemde.",
        "hashtags": ["vertrouwen", "kleine ondernemers", "verkopen", "extra"],
    }
    return suggest(provider, **defaults | values)


def test_youtube_has_a_separate_title() -> None:
    found = make("youtube")

    assert found.title == "Waarom vertrouwen verkoopt"
    assert found.content == "Niemand koopt van een vreemde."


def test_elsewhere_the_title_opens_the_text() -> None:
    found = make("linkedin")

    assert found.title == ""
    assert found.content == "Waarom vertrouwen verkoopt\n\nNiemand koopt van een vreemde."


def test_the_title_is_not_repeated() -> None:
    assert make("tiktok", title="Zelfde", description="zelfde").content == "Zelfde"


def test_at_most_three_hashtags_that_belong_to_the_clip() -> None:
    assert make("youtube").hashtags == ["#vertrouwen", "#kleineondernemers", "#verkopen"]
    assert make("instagram", hashtags=[]).hashtags == []
    assert make("tiktok", hashtags=["#AI", "AI", " "]).hashtags == ["#AI"]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_fits_every_platform_with_the_attribution_whole(provider: str) -> None:
    found = make(provider, title="woord " * 20_000, description="👍 " * 40_000, attribution=BY)
    limits = PROVIDERS[provider]

    assert found.content.endswith(f"\n\n{BY}")
    assert found.attribution == BY
    assert text_length(found.content) <= limits.text_limit
    assert len(found.title) <= (limits.title_limit or 0)


def test_youtube_gets_no_angle_brackets() -> None:
    found = make("youtube", title="Wij <3 dit", description="a > b", attribution="<Kanaal>")

    assert (found.title, found.content) == ("Wij 3 dit", "a b\n\nKanaal")


def test_nothing_to_go_on() -> None:
    found = make("instagram", title="", description="", hashtags=[])

    assert found == Suggestion(title="", content="", hashtags=[], attribution="")


def test_shorten_cuts_at_a_word() -> None:
    assert shorten("een twee drie", 9) == "een twee…"
    assert shorten("eenheelwoord", 5) == "eenh…"
    assert shorten("past", 4) == "past"
