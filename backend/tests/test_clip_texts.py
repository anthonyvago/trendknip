"""Titles and other texts: whole, honest, and never the ending."""

from __future__ import annotations

import pytest

from trendknip.pipeline import texts
from trendknip.pipeline.language import Sentence, sentences
from trendknip.pipeline.texts import Texts
from trendknip.pipeline.transcript import Transcript, Word

STORY = (
    "I lost my whole company in one single afternoon. My partner emptied the account while I was "
    "on a plane. I sat on the floor and I called my mother. She said one sentence. "
    "Two years later I bought the company back for less than the price of my car."
)


def said(text: str) -> list[Sentence]:
    words = [Word(word, i * 0.4, i * 0.4 + 0.3) for i, word in enumerate(text.split())]
    return sentences(Transcript(words=words, language="en"))


@pytest.mark.parametrize(
    ("text", "phrase"),
    [
        ("A short one.", "A short one"),
        ("Is it a question?", "Is it a question?"),
        ("The bank took everything, and nobody told us a thing", "The bank took everything"),
        ("My brother opened the door because it rained all day", "My brother opened the door"),
        ("When I landed that day every card I had was refused", None),
        ("one two three four five six seven eight nine ten", None),
        ("", None),
    ],
)
def test_whole_phrases(text: str, phrase: str | None) -> None:
    assert texts.whole_phrase(text, 30) == phrase


def test_without_ai() -> None:
    found = texts.without_ai(said(STORY))
    assert found.titles[0] == "I lost my whole company in one single afternoon"
    assert not any("car" in title or "Two years" in title for title in found.titles)
    assert found.description.startswith("I lost my whole company")
    assert "price of my car" not in found.description
    assert found.hashtags == []


def test_a_speaker_without_pauses_still_gets_a_title() -> None:
    (title,) = texts.without_ai(said("some word " * 30)).titles
    assert len(title) <= texts.MAX_TITLE
    assert "…" not in title


def test_good_texts_of_an_ai_stay() -> None:
    given = Texts(
        ["The day my company was gone", "What my mother said", "One afternoon, no company"],
        "Watch until the call",
        "How one phone call changed things.",
        ["entrepreneur", "failure"],
    )
    assert texts.checked(given, said(STORY)) == given


def test_unusable_texts_are_replaced() -> None:
    given = Texts(
        [
            "Two years later I bought the company back for a car price",  # the ending
            "I lost 48000 euros",  # nobody said that
            "A title that goes on and on without any place where it could be cut off well",
        ],
        "x " * 60,
        "",
        ["#two words", "Two Words", "x", "123", "y" * 40, "#fine", "a_b", "more"],
    )
    found = texts.checked(given, [s for s in said(STORY) if not s.numbers])
    assert "48000" not in str(found.titles)
    own = texts.without_ai(said(STORY))
    assert found.description.startswith("I lost my whole company")
    assert found.hashtags == ["twowords", "fine", "a_b"]

    found = texts.checked(Texts(given.titles[:1]), said(STORY))
    assert found.titles == own.titles


def test_a_long_description_ends_with_a_sentence() -> None:
    found = texts.checked(Texts(description="This is one sentence. " * 40), said(STORY))
    assert len(found.description) <= texts.MAX_DESCRIPTION
    assert found.description.endswith("sentence.")
