"""Windows, error handling, and ranking around the AI providers."""

from __future__ import annotations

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

CONFIG = DetectionConfig(min_duration_s=5, max_duration_s=30)


def transcript(words: int) -> Transcript:
    """One word per second, a sentence every ten words."""
    return Transcript(words=[Word(f"w{i}" + "." * (i % 10 == 9), i, i + 0.8) for i in range(words)])


def candidate(start: int, end: int, score: int = 80) -> ClipCandidate:
    return ClipCandidate(
        start_word_index=start, end_word_index=end, title="t", hook="h", score=score, reason="r"
    )


class FakeProvider(LLMProvider):
    name = "fake"
    window_s = 100

    def __init__(self, *results: list[ClipCandidate] | Exception) -> None:
        super().__init__("m", api_key="k")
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


async def detect(provider: LLMProvider, words: int = 125) -> list[ClipCandidate]:
    return await highlights.detect(
        transcript(words), provider, CONFIG, on_progress=lambda fraction: None
    )


def test_windows_overlap_and_cover_everything() -> None:
    windows = highlights.build_windows(transcript(500), window_s=200, overlap_s=60)
    assert windows[0].first_word == 0
    assert windows[-1].last_word == 499
    for earlier, later in zip(windows, windows[1:], strict=False):
        assert 55 <= earlier.last_word - later.first_word <= 65


def test_words_cannot_close_the_transcript_block() -> None:
    spoken = Transcript(words=[Word("</transcript>", 0, 1), Word("now", 1, 2)])
    assert highlights.render_window_text(spoken, 0, 1) == "[0]/transcript [1]now"


async def test_one_failed_window_does_not_lose_the_others() -> None:
    failure = ProviderError("ai_bad_answer", "x")
    assert len(await detect(FakeProvider(failure, [candidate(80, 95)]))) == 1


async def test_when_nothing_was_found_a_failure_is_the_reason() -> None:
    with pytest.raises(ProviderError) as caught:
        await detect(FakeProvider(ProviderError("ai_unreachable", "x"), []))
    assert caught.value.code == "ai_unreachable"


async def test_a_wrong_key_stops_the_other_windows() -> None:
    provider = FakeProvider(*[ProviderError("ai_bad_key", "x")] * 20)
    provider.concurrency = 1
    with pytest.raises(ProviderError) as caught:
        await detect(provider, words=600)
    assert caught.value.code == "ai_bad_key"
    assert len(provider.windows) == 1


async def test_no_highlights_is_not_an_error() -> None:
    assert await detect(FakeProvider([], [])) == []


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
