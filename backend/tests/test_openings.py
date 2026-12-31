"""What somebody notices in the first seconds of a clip."""

from __future__ import annotations

import pytest

from trendknip.pipeline import openings
from trendknip.pipeline.language import sentences
from trendknip.pipeline.openings import Opening
from trendknip.pipeline.transcript import Transcript, Word

REST = "The bank refused every card I had. My mother told me to come home. I never forgot that."


def speak(text: str, *, language: str = "en", word_s: float = 0.35) -> Transcript:
    """Even words, with a second of silence for every "|"."""
    words: list[Word] = []
    now = 0.0
    for piece in text.split():
        if piece == "|":
            now += 1
            continue
        words.append(Word(piece, now, now + word_s * 0.9))
        now += word_s
    return Transcript(words=words, language=language)


def judge(text: str, *, start_word: int = 0, start_s: float = 0.0, **how: object) -> Opening:
    transcript = speak(text, **how)  # type: ignore[arg-type]
    start_s = start_s or transcript.words[start_word].start
    last = len(transcript.words) - 1
    return openings.judge(sentences(transcript), start_word, last, start_s=start_s)


@pytest.mark.parametrize(
    ("language", "text", "warnings"),
    [
        ("en", "I lost my company in one afternoon.", ()),
        ("en", "Why do banks love it when you pay late?", ()),
        ("en", "It took me ten years to see this.", ()),
        ("en", "Um, so we had some tea in the garden.", ("filler",)),
        ("en", "Welcome back to my channel, dear friends.", ("filler",)),
        ("en", "Like I said, the house was very old.", ("filler",)),
        ("en", "One link in the chain broke that morning.", ()),
        ("en", "She emptied the account in one afternoon.", ("unclear",)),
        ("en", "But the bank did not agree with us.", ("unclear",)),
        ("en", "It is not true.", ("unclear",)),
        ("nl", "Ik raakte in één middag mijn bedrijf kwijt.", ()),
        ("nl", "Nou ja, we dronken thee in de tuin.", ("filler",)),
        ("nl", "Zij haalde in één middag de rekening leeg.", ("unclear",)),
        ("nl", "Daarom geloofde de bank ons niet meer.", ("unclear",)),
        ("en", "I | lost my company in one afternoon.", ("silence",)),
        ("en", "word " * 30 + "end.", ("slow",)),
    ],
)
def test_warnings(language: str, text: str, warnings: tuple[str, ...]) -> None:
    assert judge(f"{text} {REST}", language=language).warnings == warnings


def test_slow_speech() -> None:
    assert judge(f"I lost my company. {REST}", word_s=0.9).warnings == ("slow",)


def test_silence_before_the_first_word() -> None:
    assert judge(f"| I lost my company in one afternoon. {REST}").warnings == ()
    assert judge(f"| I lost my company in one afternoon. {REST}", start_s=0.1).warnings == (
        "silence",
    )


def test_a_better_start() -> None:
    found = judge(f"Um, so we had some tea. And we sat down. I lost my company that day. {REST}")
    assert found.text == "Um, so we had some tea."
    assert found.better_start_word == 10


def test_no_better_start_without_enough_left() -> None:
    assert judge("Um, so we had some tea. I lost my company that day.").better_start_word is None


def test_in_the_middle_of_a_sentence() -> None:
    found = judge(f"I lost my whole company in one afternoon. {REST}", start_word=3)
    assert found.text == "whole company in one afternoon."
    assert "unclear" in found.warnings


def test_a_start_after_the_point_is_not_better() -> None:
    transcript = speak(f"Um, so I lost my company. {REST}")
    found = openings.judge(
        sentences(transcript), 0, len(transcript.words) - 1, start_s=0, payoff_word=5
    )
    assert found.better_start_word is None
