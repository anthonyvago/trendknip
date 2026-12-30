"""Suggested texts, without AI."""

from __future__ import annotations

import pytest

from trendknip.publish.providers import PROVIDERS, text_length
from trendknip.publish.texts import Suggestion, hashtags, shorten, suggest

TRANSCRIPT = """
    Kijk, eigenlijk is marketing gewoon verkopen. Mensen kopen vertrouwen, en vertrouwen
    kost tijd. Marketing zonder vertrouwen werkt niet, want klanten merken dat natuurlijk.
"""
BY = "Bron: Kanaal, CC BY"


def make(provider: str, **values: str) -> Suggestion:
    defaults = {
        "title": "Waarom vertrouwen verkoopt",
        "hook": "Niemand koopt van een vreemde.",
        "transcript": TRANSCRIPT,
        "language": "nl",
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


def test_the_title_is_not_repeated_as_hook() -> None:
    assert make("tiktok", title="Zelfde", hook="zelfde").content == "Zelfde"


@pytest.mark.parametrize("provider", PROVIDERS)
def test_fits_every_platform_with_the_attribution_whole(provider: str) -> None:
    found = make(provider, title="woord " * 20_000, hook="👍 " * 40_000, attribution=BY)
    limits = PROVIDERS[provider]

    assert found.content.endswith(f"\n\n{BY}")
    assert found.attribution == BY
    assert text_length(found.content) <= limits.text_limit
    assert len(found.title) <= (limits.title_limit or 0)
    assert len(found.hashtags) <= limits.hashtags


def test_youtube_gets_no_angle_brackets() -> None:
    found = make("youtube", title="Wij <3 dit", hook="a > b", attribution="<Kanaal>")

    assert (found.title, found.content) == ("Wij 3 dit", "a b\n\nKanaal")


def test_nothing_to_go_on() -> None:
    found = make("instagram", title="", hook="", transcript="", language="")

    assert found == Suggestion(title="", content="", hashtags=[], attribution="")


def test_shorten_cuts_at_a_word() -> None:
    assert shorten("een twee drie", 9) == "een twee…"
    assert shorten("eenheelwoord", 5) == "eenh…"
    assert shorten("past", 4) == "past"


def test_hashtags_say_something_about_the_subject() -> None:
    assert hashtags("Waarom vertrouwen verkoopt", TRANSCRIPT, "nl", 3) == [
        "#vertrouwen",
        "#verkoopt",
        "#marketing",
    ]


def test_an_unknown_language_only_uses_long_words() -> None:
    text = "warum warum Vertrauen Vertrauen"

    assert hashtags("", text, "de", 5) == ["#vertrauen"]
