"""Where sentences end, and which of them say nothing."""

from __future__ import annotations

import pytest

from trendknip.pipeline.language import Sentence, sentences
from trendknip.pipeline.transcript import Transcript, Word


def split(text: str, *, language: str = "en") -> list[Sentence]:
    """Even words. A "/" is a pause of half a second."""
    words: list[Word] = []
    now = 0.0
    for piece in text.split():
        if piece == "/":
            now += 0.5
            continue
        words.append(Word(piece, now, now + 0.3))
        now += 0.35
    return sentences(Transcript(words=words, language=language))


@pytest.mark.parametrize(
    ("language", "text"),
    [
        ("en", "At six in the morning my husband stopped breathing."),
        ("en", "One broken link in a chain killed two men."),
        ("en", "You know what nobody tells you about running?"),
        ("en", "The English Channel is colder than you think."),
        ("en", "Say hello to the man who saved my life."),
        ("en", "So nice of them, and so wrong."),
        ("nl", "Het kanaal van Suez lag zes dagen dicht."),
        ("nl", "Zo krijg je elke koffer dicht."),
        ("nl", "Weet je wat niemand je vertelt?"),
        ("nl", "Die dag vergeet ik nooit meer."),
        ("en", "OK is the most expensive word I ever said."),
        ("en", "Good morning is what he said before he fired me."),
        ("en", "Subscribe buttons ruined my marriage."),
        ("en", "Thanks to one comment I lost my job."),
        ("nl", "Goedemorgen zeggen heeft mij mijn baan gekost."),
        ("nl", "Ja is het duurste woord dat ik ooit zei."),
        ("nl", "Deze video heeft mij mijn huis gekost."),
    ],
)
def test_ordinary_sentences_say_something(language: str, text: str) -> None:
    (sentence,) = split(text, language=language)
    assert not sentence.says_nothing
    assert sentence.warm_up == 0


@pytest.mark.parametrize(
    ("language", "text"),
    [
        ("en", "Hey everybody, welcome back."),
        ("en", "Well, good morning to you all."),
        ("en", "Before we start, don't forget to subscribe."),
        ("en", "Um, yeah, okay."),
        ("en", "The link is in the description."),
        ("en", "Thanks for watching, see you next time."),
        ("nl", "Hallo allemaal!"),
        ("nl", "Leuk dat je weer kijkt."),
        ("nl", "Fijn dat jullie er weer zijn."),
        ("nl", "De link staat in de beschrijving."),
        ("nl", "Vergeet niet te abonneren."),
        ("nl", "Nou ja, eh."),
    ],
)
def test_greetings_and_the_channel_say_nothing(language: str, text: str) -> None:
    (sentence,) = split(text, language=language)
    assert sentence.says_nothing


@pytest.mark.parametrize(
    ("language", "text", "words"),
    [
        ("nl", "Nou, die automaat heeft meer opgebracht dan alle koeien.", 1),
        ("en", "Well, um, the bank called.", 2),
        ("en", "You know, the bank called.", 2),
        ("en", "Like I said, the bank called.", 3),
    ],
)
def test_warming_up_is_only_the_first_words(language: str, text: str, words: int) -> None:
    (sentence,) = split(text, language=language)
    assert sentence.warm_up == words
    assert not sentence.says_nothing


def test_without_punctuation_the_pauses_count() -> None:
    parts = ["so the biggest mistake i made", "was i never looked at the roof"] * 6
    found = split(" / ".join(parts))
    assert [sentence.text for sentence in found] == parts


def test_a_pause_inside_a_real_sentence_does_not_end_it() -> None:
    (sentence,) = split("And then / after all those years / he finally said it.")
    assert sentence.last == 9


def test_no_punctuation_and_no_pauses() -> None:
    found = split("word " * 200)
    assert found[0].first == 0
    assert found[-1].last == 199
    assert all(a.last + 1 == b.first for a, b in zip(found, found[1:], strict=False))
