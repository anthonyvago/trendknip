"""Windows, error handling, and ranking around the AI providers."""

from __future__ import annotations

import asyncio
import json
from bisect import bisect_left
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from trendknip.pipeline import highlights
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.providers import (
    ClipCandidate,
    DetectionConfig,
    LLMProvider,
    ModelChoice,
    ProviderError,
    TranscriptWindow,
)
from trendknip.providers.base import parse_answer, render_window_prompt

CONFIG = DetectionConfig(min_duration_s=5, max_duration_s=30)


def transcript(words: int) -> Transcript:
    """One word per second, a sentence every ten words."""
    return Transcript(words=[Word(f"w{i}" + "." * (i % 10 == 9), i, i + 0.8) for i in range(words)])


def candidate(start: int, end: int, score: int = 80) -> ClipCandidate:
    return ClipCandidate(
        start_word_index=start, end_word_index=end, titles=["t"], score=score, reason="r"
    )


class FakeProvider(LLMProvider):
    name = "fake"
    window_s = 100

    def __init__(self, *results: list[ClipCandidate] | Exception) -> None:
        super().__init__("m", base_url="https://ai.example.com")
        self.results = list(results)
        self.windows: list[TranscriptWindow] = []

    async def detect_highlights(
        self, window: TranscriptWindow, config: DetectionConfig
    ) -> list[ClipCandidate]:
        self.windows.append(window)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    async def _complete(self, system: str, user: str) -> str:
        raise NotImplementedError

    async def _list_models(self) -> list[ModelChoice]:
        raise NotImplementedError


@pytest.fixture
def results(tmp_path: Path) -> Path:
    return tmp_path / "answers"


async def detect(provider: LLMProvider, results: Path, words: int = 125) -> list[ClipCandidate]:
    """With 125 words there are two windows."""
    return await highlights.detect(
        transcript(words), provider, CONFIG, results=results, on_progress=lambda fraction: None
    )


def spread(*pauses: tuple[int, float], words: int = 600) -> Transcript:
    """Three words per second, with long silences before the given words."""
    result: list[Word] = []
    now = 0.0
    for index in range(words):
        now += dict(pauses).get(index, 0.0)
        result.append(Word(f"w{index}", now, now + 0.3))
        now += 1 / 3
    return Transcript(words=result)


SPREADS = {
    "even": spread(words=6000),
    "one long silence": spread((300, 900.0)),
    "almost a window of silence": spread((300, 425.0)),
    "a few words now and then": spread(*((i, 200.0) for i in range(0, 600, 5))),
    "a whole day": spread(words=100_000),
    "one word": spread(words=1),
}


@pytest.mark.parametrize("name", SPREADS)
@pytest.mark.parametrize(("window_s", "overlap_s"), [(480, 60), (240, 90), (240, 180)])
def test_windows(name: str, window_s: float, overlap_s: float) -> None:
    spoken = SPREADS[name]
    words = spoken.words
    windows = highlights.build_windows(spoken, window_s=window_s, overlap_s=overlap_s)
    assert windows[0].first_word == 0
    assert windows[-1].last_word == len(words) - 1

    # Every window adds words, and the number of requests stays sane.
    ends = [window.last_word for window in windows]
    assert ends == sorted(set(ends))
    pauses = sum(after.start - before.start > 5 for before, after in pairwise(words))
    assert len(windows) <= min(highlights.MAX_WINDOWS, 2 + (len(words) / 3 + 5 * pauses) / 80)

    # Whatever continues after the end of a window lies in the next one as a whole.
    starts = [word.start for word in words]
    for earlier, later in pairwise(windows):
        after = earlier.last_word + 1
        assert later.first_word <= min(after, bisect_left(starts, words[after].end - overlap_s))


async def test_the_overlap_follows_the_longest_clip(results: Path) -> None:
    provider = FakeProvider([], [], [], [])
    config = DetectionConfig(min_duration_s=5, max_duration_s=120)
    await highlights.detect(
        transcript(500), provider, config, results=results, on_progress=lambda _: None
    )
    for earlier, later in pairwise(provider.windows):
        assert earlier.last_word - later.first_word >= 119


def test_words_cannot_close_the_transcript_block() -> None:
    spoken = Transcript(words=[Word("</transcript>", 0, 1), Word("now", 1, 2)])
    assert highlights.render_window_text(spoken, 0, 1) == "[0]/transcript [1]now"


@pytest.mark.parametrize("code", ["ai_bad_answer"])
async def test_one_odd_window_does_not_lose_the_others(results: Path, code: str) -> None:
    failure = ProviderError(code, "x")
    assert len(await detect(FakeProvider(failure, [candidate(80, 95)]), results)) == 1


async def test_when_nothing_was_found_a_failure_is_the_reason(results: Path) -> None:
    with pytest.raises(ProviderError) as caught:
        await detect(FakeProvider(ProviderError("ai_bad_answer", "x"), []), results)
    assert caught.value.code == "ai_bad_answer"


@pytest.mark.parametrize("code", ["ai_model_slow", "ai_ollama_unreachable", "ai_model_unusable"])
async def test_a_lost_connection_is_not_a_finished_analysis(results: Path, code: str) -> None:
    """And the windows that were answered are not asked, and paid, again."""
    first = FakeProvider([candidate(10, 25)], ProviderError(code, "x"), *[[]] * 20)
    first.concurrency = 1
    with pytest.raises(ProviderError) as caught:
        await detect(first, results, words=400)
    assert caught.value.code == code
    assert len(first.windows) == 2, "nothing more is asked after such an error"

    second = FakeProvider(*[[candidate(300, 320)]] * 20)
    found = await detect(second, results, words=400)
    assert first.windows[0] not in second.windows
    assert second.windows[0] == first.windows[1]
    assert found[0] == candidate(10, 25)

    third = FakeProvider()
    assert await detect(third, results, words=400) == found


async def test_another_question_gets_a_new_answer(results: Path) -> None:
    await detect(FakeProvider([], []), results)
    other = FakeProvider([], [])
    other.model = "another"
    await detect(other, results)
    assert len(other.windows) == 2


async def test_a_damaged_answer_is_asked_again(results: Path) -> None:
    await detect(FakeProvider([], []), results)
    next(results.iterdir()).write_text('{"clips": [{')
    provider = FakeProvider([])
    await detect(provider, results)
    assert len(provider.windows) == 1


async def test_a_missing_model_stops_the_other_windows(results: Path) -> None:
    provider = FakeProvider(*[ProviderError("ai_model_missing", "x")] * 20)
    provider.concurrency = 1
    with pytest.raises(ProviderError) as caught:
        await detect(provider, results, words=600)
    assert caught.value.code == "ai_model_missing"
    assert len(provider.windows) == 1


async def test_no_highlights_is_not_an_error(results: Path) -> None:
    assert await detect(FakeProvider([], []), results) == []


def test_clips_are_deduplicated_ranked_and_labelled() -> None:
    clips = highlights.build_clips(
        transcript(100),
        [candidate(10, 29, 70), candidate(12, 29, 60), candidate(50, 69, 90)],
        CONFIG,
        job_id="job",
        provider="ollama",
        duration_s=100,
    )
    assert [(clip.rank, clip.score) for clip in clips] == [(1, 90), (2, 70)]
    assert {clip.provider for clip in clips} == {"ollama"}


def test_clips_end_with_the_video() -> None:
    (clip,) = highlights.build_clips(
        transcript(30),
        [candidate(10, 29)],
        CONFIG,
        job_id="job",
        provider="quick",
        duration_s=29.9,
    )
    assert clip.end_s == 29.9


async def test_answers_of_the_previous_version_are_used(results: Path) -> None:
    """They were paid for, for example before an update in the middle of an analysis."""
    first = FakeProvider([], [])
    await detect(first, results)
    results_of_old = results.with_name("old")
    results_of_old.mkdir()
    old = {
        "start_word_index": 10,
        "end_word_index": 25,
        "title": "Old",
        "hook": "h",
        "score": 80,
        "reason": "r",
    }
    for window in first.windows:
        name = first.request_ids(window, CONFIG)[1]
        (results_of_old / f"{name}.json").write_text(json.dumps({"clips": [old]}))

    second = FakeProvider()
    found = await detect(second, results_of_old)
    assert second.windows == []
    assert found[0].titles == ["Old"]


def test_a_greeting_in_front_is_skipped() -> None:
    texts = "Welcome back everybody. Um, so. I lost my company in one single afternoon. "
    texts += "My mother saved me with one sentence that I never forgot."
    words = [Word(text, i * 0.6, i * 0.6 + 0.5) for i, text in enumerate(texts.split())]
    (clip,) = highlights.build_clips(
        Transcript(words=words, language="en"),
        [candidate(0, len(words) - 1)],
        CONFIG,
        job_id="job",
        provider="ollama",
        duration_s=60,
    )
    assert words[clip.start_word].text == "I"
    assert clip.payoff_word == clip.end_word == len(words) - 1


def test_weak_moments_are_left_out() -> None:
    clips = highlights.build_clips(
        transcript(100), [candidate(10, 29, 40)], CONFIG, job_id="j", provider="p", duration_s=100
    )
    assert clips == []


def test_an_ai_hears_what_the_video_is_about() -> None:
    words = ["bread", "the", "bakery"] * 5 + ["once"]
    spoken = Transcript(words=[Word(w, i, i + 0.5) for i, w in enumerate(words)], language="en")
    (window,) = highlights.build_windows(spoken, window_s=100, overlap_s=10)
    assert window.subjects == ["bread", "bakery"]


@pytest.mark.parametrize(
    ("opening", "stays"),
    [
        ("Hello darling, that is what he said.", True),
        ("Subscribe buttons ruined my marriage.", True),
        ("Hey everybody, welcome back to the channel.", False),
        ("Please like and subscribe.", False),
    ],
)
def test_only_a_whole_greeting_is_skipped(opening: str, stays: bool) -> None:
    texts = f"{opening} Then he shot my brother in the leg. "
    texts += "I have not spoken to that man for the last thirty years."
    words = [Word(text, i * 0.5, i * 0.5 + 0.4) for i, text in enumerate(texts.split())]
    (clip,) = highlights.build_clips(
        Transcript(words=words, language="en"),
        [candidate(0, len(words) - 1)],
        CONFIG,
        job_id="job",
        provider="ollama",
        duration_s=60,
    )
    assert clip.start_word == (0 if stays else len(opening.split()))


# --------------------------------------------------------------------------
# One number per line, for a slow computer
# --------------------------------------------------------------------------

SPOKEN = "Nobody tells you this. Growing cost me money. So I fired my biggest client. Bye now."


def lines_of(text: str) -> TranscriptWindow:
    words = [Word(word, i / 2, i / 2 + 0.4) for i, word in enumerate(text.split())]
    (window,) = highlights.build_windows(
        Transcript(words=words, language="en"), window_s=240, overlap_s=90, by_line=True
    )
    return window


def test_every_sentence_gets_one_number() -> None:
    window = lines_of(SPOKEN)
    assert window.text.splitlines() == [
        "[0] Nobody tells you this.",
        "[4] Growing cost me money.",
        "[8] So I fired my biggest client.",
        "[14] Bye now.",
    ]


def test_speech_without_periods_still_gets_numbers() -> None:
    lines = lines_of(" ".join(["word"] * 100)).lines
    assert lines[0] == 0
    assert max(later - earlier for earlier, later in pairwise([*lines, 100])) <= 30


@pytest.mark.parametrize("payoff", ["my biggest client.", "something else entirely was said"])
def test_the_number_of_a_line_stands_for_the_whole_line(payoff: str) -> None:
    answer = {
        "start_word_index": 0,
        "hook": "Nobody tells you this",
        "payoff_word_index": 8,
        "payoff": payoff,
        "score": 80,
    }
    (clip,) = parse_answer(json.dumps({"clips": [answer]}), lines_of(SPOKEN))
    assert (clip.start_word_index, clip.end_word_index) == (0, 13)


# --------------------------------------------------------------------------
# Telling what the AI is doing
# --------------------------------------------------------------------------


async def test_a_long_wait_is_explained(results: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(highlights, "TELL_EVERY_S", 0.02)

    class Slow(FakeProvider):
        concurrency = 1

        async def detect_highlights(self, *_: Any) -> list[ClipCandidate]:
            await asyncio.sleep(0.15)
            return []

    told: list[highlights.Thinking] = []
    await highlights.detect(
        transcript(125),
        Slow(),
        CONFIG,
        results=results,
        on_progress=lambda _: None,
        on_thinking=told.append,
    )
    first = [now for now in told if now.part == 1]
    second = [now for now in told if now.part == 2]
    assert first and second
    assert {now.parts for now in told} == {2}
    # Nobody knows how long a part takes before one is done.
    assert {now.seconds_left for now in first} == {None}
    assert all(now.seconds_left is not None and now.seconds_left < 0.4 for now in second)
    assert second[-1].seconds > second[0].seconds
    assert all(now.share <= 0.9 for now in told)


def test_a_small_model_hears_the_language_again_at_the_end() -> None:
    window = lines_of(SPOKEN)
    assert render_window_prompt(window, CONFIG, "highlight_lines_v1").endswith(
        "The transcript is in English, so write in English."
    )
    assert "is in English" not in render_window_prompt(replace(window, lines=[]), CONFIG)
