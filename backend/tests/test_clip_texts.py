"""Titles and other texts: whole, honest, and never the ending."""

from __future__ import annotations

import pytest

from trendknip.pipeline import texts
from trendknip.pipeline.language import Sentence, sentences
from trendknip.pipeline.numbers import numbers_in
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


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("We threw away 60 loaves", {60}),
        ("two hundred and fifty dollars", {250}),
        ("twenty two thousand", {22_000}),
        ("I owed them forty thousand pounds", {40_000}),
        ("40 thousand, or 40k, or 40.000", {40_000}),
        ("three hundred dollars and nine lamps", {300, 9}),
        ("one million two hundred thousand and five", {1_200_005}),
        ("nineteen ninety four", {19, 94}),
        ("two and three, or four", {2, 3, 4}),
        ("a hundred", {100}),
        ("tweeduizend negen", {2009}),
        ("drie miljoen, zevenendertig en twee", {3_000_000, 37, 2}),
        ("vierenvijftig was hij", {54}),
        ("honderdtwintig koeien", {120}),
        ("1.000 euro en 2,5 procent", {1000, 2.5}),
        ("we often attend, and the tent is even heavier", set()),
    ],
)
def test_numbers_in_figures_and_words(text: str, numbers: set[float]) -> None:
    assert numbers_in(text) == numbers


LOAVES = (
    "My bakery almost closed in its third month. We threw away sixty loaves a day. "
    "Then a lady said that nobody buys bread after eleven. "
    "The problem was never the bread, it was the clock."
)


@pytest.mark.parametrize(
    ("title", "usable"),
    [
        ("Why we threw away 60 loaves a day", True),
        ("Sixty loaves in the bin, every day", True),
        ("How I made 500000 dollars", False),
        ("Seventy loaves in the bin", False),
        ("It was the clock", False),
        ("More at www.evil.example", False),
        ("Read it on evil.com today", False),
    ],
)
def test_each_title_is_checked(title: str, usable: bool) -> None:
    found = texts.checked(Texts([title]), said(LOAVES)).titles
    assert (title in found) is usable


@pytest.mark.parametrize(
    ("said_text", "title", "usable"),
    [
        ("I owed them forty thousand pounds", "How I came to owe 40 pounds", False),
        ("I owed them forty thousand pounds", "How I came to owe 40,000 pounds", True),
        ("We bought three hundred lamps", "Why we bought 3 lamps", False),
        ("Wij kochten driehonderd lampen", "Waarom wij 300 lampen kochten", True),
    ],
)
def test_a_part_of_a_number_is_another_number(said_text: str, title: str, usable: bool) -> None:
    inside = said(f"{said_text} for the shop. Nobody ever thanked us. That was the last time.")
    assert (title in texts.checked(Texts([title]), inside).titles) is usable


def test_a_description_loses_only_the_sentences_that_are_wrong() -> None:
    given = (
        "A bakery is in trouble. It turns out the problem was the clock. Buy at http://x.nl now."
    )
    found = texts.checked(Texts(description=given, hashtags=["bread", "evil.com"]), said(LOAVES))
    assert found.description == "A bakery is in trouble."
    assert found.hashtags == ["bread"]
