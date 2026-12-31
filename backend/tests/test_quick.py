"""Selection without AI: repeatable, readable, and silent about dull talk.

How good the choices are is measured in ``test_moments.py``.
"""

from __future__ import annotations

import re

import pytest

from trendknip.pipeline import quick
from trendknip.pipeline.highlights import build_clips
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.providers import DetectionConfig

CONFIG = DetectionConfig(min_duration_s=8, max_duration_s=30, max_clips=5)
PLAIN = "Het was gisteren rustig en grijs in de stad."
STRONG = (
    "Waarom vertelt niemand je dit over geld?",
    "Je bank verdient het meest als jij te laat betaalt.",
    "Betaal dus nooit meer op de laatste dag.",
)


def speak(*sentences: str, language: str = "nl", word_s: float = 0.4) -> Transcript:
    """Even word times, a breath after each sentence, and a longer one around ``STRONG``."""
    words: list[Word] = []
    time = 0.0
    for sentence in sentences:
        if words and (sentence == STRONG[0] or words[-1].text == STRONG[-1].split()[-1]):
            time += 1.0
        for text in sentence.split():
            words.append(Word(text, time, time + word_s * 0.9))
            time += word_s
        time += 0.2
    return Transcript(words=words, language=language)


def test_the_strong_part_and_nothing_around_it() -> None:
    transcript = speak(*[PLAIN] * 6, *STRONG, *[PLAIN] * 6)
    (clip,) = quick.select(transcript, CONFIG)
    text = transcript.text_between(clip.start_word_index, clip.end_word_index)
    assert text == " ".join(STRONG)
    assert clip.reason.startswith("quick:question")


@pytest.mark.parametrize("transcript", [Transcript(), speak(PLAIN), speak(*[PLAIN] * 40)])
def test_dull_talk_gives_nothing(transcript: Transcript) -> None:
    assert quick.select(transcript, CONFIG) == []


def test_an_unknown_language_still_works() -> None:
    transcript = speak(*[PLAIN] * 5, *STRONG, *[PLAIN] * 5, language="")
    assert quick.select(transcript, CONFIG)


def test_clips_are_whole_sentences_within_the_limits_and_do_not_overlap() -> None:
    transcript = speak(*[PLAIN, PLAIN, *STRONG, PLAIN] * 8)
    clips = quick.select(transcript, CONFIG)
    assert len(clips) == CONFIG.max_clips
    spans = sorted((clip.start_word_index, clip.end_word_index) for clip in clips)
    for start, end in spans:
        first, last = transcript.time_range(start, end)
        assert CONFIG.min_duration_s <= last - first <= CONFIG.max_duration_s
        assert start == 0 or transcript.words[start - 1].ends_sentence
        assert transcript.words[end].ends_sentence
    assert all(a[1] < b[0] for a, b in zip(spans, spans[1:], strict=False))


def test_speech_without_punctuation_is_cut_at_pauses() -> None:
    texts = ("nooit", "geld", "je", "honderd", *(f"woord{i}" for i in range(21))) * 8
    words = [
        Word(text, start := i * 0.4 + (i // 25) * 1.5, start + 0.3) for i, text in enumerate(texts)
    ]
    clips = quick.select(Transcript(words=words, language="nl"), CONFIG)
    assert clips
    assert all(clip.start_word_index % 25 == 0 for clip in clips)


def test_the_same_input_gives_the_same_clips() -> None:
    transcript = speak(*[PLAIN, *STRONG] * 15)
    assert quick.select(transcript, CONFIG) == quick.select(transcript, CONFIG)


def test_scores_and_reasons() -> None:
    clips = quick.select(speak(*[PLAIN, *STRONG] * 5), CONFIG)
    assert clips
    for clip in clips:
        assert quick.MIN_SCORE <= clip.score <= 100
        # The interface translates these; docs/API.md lists them.
        codes = "question|number|signal|contrast|ending|pause|length"
        assert re.fullmatch(rf"quick:({codes})(,({codes}))*", clip.reason)


def test_long_videos_are_quick_to_judge() -> None:
    assert len(quick.select(speak(*[PLAIN, *STRONG] * 750), DetectionConfig())) == 10


def test_through_to_ranked_clips() -> None:
    transcript = speak(*[PLAIN] * 5, *STRONG, *[PLAIN] * 12)
    (clip,) = build_clips(
        transcript,
        quick.select(transcript, CONFIG),
        CONFIG,
        job_id="job",
        provider="quick",
        duration_s=transcript.duration,
    )
    assert (clip.rank, clip.provider) == (1, "quick")
    assert clip.title == clip.titles[0] == STRONG[0]
    assert transcript.words[clip.payoff_word or 0].text == "dag."
