"""Selection without AI: measurable, repeatable, and readable."""

from __future__ import annotations

import re

import pytest

from trendknip.pipeline import quick
from trendknip.pipeline.highlights import build_clips
from trendknip.pipeline.prepare import Silence
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.providers import DetectionConfig

CONFIG = DetectionConfig(min_duration_s=10, max_duration_s=30, max_clips=5)
PLAIN = "Het weer was gisteren rustig en grijs in de hele stad."


def speak(*sentences: str, language: str = "nl", word_s: float = 0.4) -> Transcript:
    """A transcript with even word times and a short pause after each sentence."""
    words: list[Word] = []
    time = 0.0
    for sentence in sentences:
        for text in sentence.split():
            words.append(Word(text, time, time + word_s * 0.9))
            time += word_s
        time += 0.2
    return Transcript(words=words, language=language)


def best(transcript: Transcript, silences: list[Silence] | None = None) -> tuple[str, str]:
    """The spoken text and the reason of the first choice."""
    clip = quick.select(transcript, silences or [], CONFIG)[0]
    return transcript.text_between(clip.start_word_index, clip.end_word_index), clip.reason


def test_a_question_makes_the_best_opening() -> None:
    question = "Waarom stoppen zoveel mensen met hardlopen na de zomer?"
    text, reason = best(speak(*[PLAIN] * 6, question, *[PLAIN] * 6))
    assert text.startswith("Waarom")
    assert reason.startswith("quick:question")


@pytest.mark.parametrize(
    ("language", "filler", "sentence"),
    [
        ("nl", PLAIN, "We verkochten er 300 op zaterdag en tachtig procent kwam terug."),
        (
            "en",
            "The weather was calm and grey in the whole city yesterday.",
            "We sold 300 of them on Saturday and eighty percent came back.",
        ),
    ],
)
def test_numbers_count_in_both_languages(language: str, filler: str, sentence: str) -> None:
    transcript = speak(*[filler] * 8, sentence, *[filler] * 8, language=language)
    text, reason = best(transcript)
    assert "300" in text
    assert "number" in reason


def test_an_unknown_language_still_works() -> None:
    transcript = speak(*[PLAIN] * 5, "Why does nobody know this?", *[PLAIN] * 5, language="")
    assert "Why" in best(transcript)[0]


def test_faster_speech_scores_higher() -> None:
    words = speak(*[PLAIN] * 6).words
    offset = words[-1].end + 0.2
    fast = speak(*[PLAIN] * 8, word_s=0.2).words
    slow = speak(*[PLAIN] * 6).words
    end = offset + fast[-1].end + 0.2
    transcript = Transcript(
        words=[
            *words,
            *(Word(w.text, w.start + offset, w.end + offset) for w in fast),
            *(Word(w.text, w.start + end, w.end + end) for w in slow),
        ],
        language="nl",
    )
    clip = quick.select(transcript, [], CONFIG)[0]
    assert "pace" in clip.reason
    in_fast_part = clip.end_word_index - max(clip.start_word_index, len(words))
    assert in_fast_part > (clip.end_word_index - clip.start_word_index) / 2


def test_silent_parts_score_lower() -> None:
    transcript = speak(*[PLAIN] * 12)
    quiet_start = Silence(0.0, transcript.duration / 2)
    clip = quick.select(transcript, [quiet_start], CONFIG)[0]
    assert transcript.words[clip.start_word_index].start >= quiet_start.end - 5


def test_greetings_and_weak_openers_are_avoided() -> None:
    transcript = speak(
        "Welkom op mijn kanaal en abonneer je vooral meteen even hier beneden.",
        "En dat was toen ook al zo in de hele stad daar.",
        *[PLAIN] * 6,
    )
    text, _ = best(transcript)
    assert text.startswith("Het weer")


def test_blocks_are_whole_sentences_within_the_limits_and_do_not_overlap() -> None:
    transcript = speak(*[PLAIN] * 40)
    clips = quick.select(transcript, [], CONFIG)
    assert len(clips) == CONFIG.max_clips
    spans = sorted((clip.start_word_index, clip.end_word_index) for clip in clips)
    for start, end in spans:
        first, last = transcript.time_range(start, end)
        assert CONFIG.min_duration_s <= last - first <= CONFIG.max_duration_s
        assert start == 0 or transcript.words[start - 1].ends_sentence
        assert transcript.words[end].ends_sentence
    assert all(a[1] < b[0] for a, b in zip(spans, spans[1:], strict=False))


def test_speech_without_punctuation_is_cut_at_pauses() -> None:
    words = [Word(f"woord{i}", i * 0.4 + (i // 25) * 1.5, i * 0.4 + 0.3) for i in range(200)]
    for word in words:
        word.end = word.start + 0.3
    clips = quick.select(Transcript(words=words, language="nl"), [], CONFIG)
    assert clips
    assert all(clip.start_word_index % 25 == 0 for clip in clips)


def test_the_same_input_gives_the_same_clips() -> None:
    transcript = speak(*[PLAIN, "Is dat zo?", "Er zijn er 12."] * 15)
    assert quick.select(transcript, [], CONFIG) == quick.select(transcript, [], CONFIG)


@pytest.mark.parametrize("transcript", [Transcript(), speak(PLAIN)])
def test_too_little_speech_gives_nothing(transcript: Transcript) -> None:
    assert quick.select(transcript, [], CONFIG) == []


def test_texts_scores_and_reasons() -> None:
    long_question = "Waarom " + "zou iemand dat ooit willen doen " * 5 + "eigenlijk?"
    transcript = speak(*[PLAIN] * 5, long_question, "Dat kost 100 euro.", *[PLAIN] * 5)
    for clip in quick.select(transcript, [], CONFIG):
        assert 0 < len(clip.title) <= quick.MAX_TITLE_CHARS
        assert 0 < len(clip.hook) <= quick.MAX_HOOK_CHARS
        assert 0 <= clip.score <= 100
        # The interface translates these; docs/API.md lists them.
        codes = "question|number|signal|pace|pause|length"
        assert re.fullmatch(rf"quick:({codes})(,({codes}))*", clip.reason)


def test_long_videos_are_quick_to_judge() -> None:
    transcript = speak(*[PLAIN, "Waarom is dat zo?"] * 1500)
    assert len(quick.select(transcript, [], DetectionConfig())) == 10


def test_through_to_ranked_clips() -> None:
    transcript = speak(*[PLAIN] * 5, "Waarom vertelt niemand je dit?", *[PLAIN] * 12)
    clips = build_clips(
        transcript,
        quick.select(transcript, [], CONFIG),
        CONFIG,
        job_id="job",
        provider="quick",
        duration_s=transcript.duration,
    )
    assert [clip.rank for clip in clips] == list(range(1, len(clips) + 1))
    assert [clip.score for clip in clips] == sorted((c.score for c in clips), reverse=True)
    assert {clip.provider for clip in clips} == {"quick"}
    assert clips[0].title == "Waarom vertelt niemand je dit?"
