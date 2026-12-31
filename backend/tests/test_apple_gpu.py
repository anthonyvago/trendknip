"""The graphics chip of a Mac: when it is used, and what happens when it fails.

The real chip only exists on a Mac; ``scripts/measure_speech.py`` measures there. The test
with a real model runs the same process on the processor.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from spoken import say

from trendknip import system
from trendknip.config import WhisperSettings
from trendknip.errors import JobCancelled
from trendknip.pipeline import ffmpeg, transcribe
from trendknip.pipeline.engines import apple_gpu, faster_whisper
from trendknip.pipeline.engines.apple_gpu import AppleGpuEngine, Trial, judge
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.system import GPUInfo

GOOD = Trial(gain=2.0, same_words=0.97, median_s=0.0, p95_s=0.1)
#: Different from each other, as in normal speech.
WORDS = [hashlib.sha256(bytes([number])).hexdigest()[:6] for number in range(120)]


def heard(texts: list[str], *, late: float = 0.0) -> Transcript:
    return Transcript(words=[Word(t, i + late, i + 0.5 + late) for i, t in enumerate(texts)])


class Mac:
    """A Mac of which the parts can be broken. Counts what was used."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.used: list[str] = []
        self.chip = heard(WORDS)
        self.error: Exception | None = None
        self.trial: Trial | None | Exception = GOOD
        self.minutes = 10
        monkeypatch.setattr(system, "gpu", lambda: GPUInfo(accel="mps", name="Apple M9"))
        monkeypatch.setattr(apple_gpu, "compare", self._compare)
        monkeypatch.setattr(apple_gpu, "run", self._run)
        monkeypatch.setattr(faster_whisper, "load_audio", self._load)
        monkeypatch.setattr(FasterWhisperEngine, "transcribe", self._processor)

    def _load(self, _: Path) -> np.ndarray:
        return np.zeros(self.minutes * 60 * 16_000, dtype=np.float32)

    def _compare(self, *_: Any) -> Trial | None:
        self.used.append("trial")
        if isinstance(self.trial, Exception):
            raise self.trial
        return self.trial

    def _run(self, *_: Any) -> Transcript:
        self.used.append("chip")
        if self.error:
            raise self.error
        return self.chip

    def _processor(self, *_: Any, **__: Any) -> Transcript:
        self.used.append("processor")
        return heard(["processor"])

    def transcribe(self, model: str = "small") -> list[str]:
        """What a job uses."""
        self.used = []
        AppleGpuEngine().transcribe(
            Path("a.wav"),
            Path(model),
            WhisperSettings(),
            on_progress=lambda _: None,
            cancelled=lambda: False,
        )
        return self.used


@pytest.fixture
def mac(monkeypatch: pytest.MonkeyPatch, trendknip_home: Path) -> Mac:
    return Mac(monkeypatch)


class TestChoice:
    def test_a_trial_comes_first_and_only_once_per_model(self, mac: Mac) -> None:
        assert mac.transcribe() == ["trial", "chip"]
        assert mac.transcribe() == ["chip"]
        assert mac.transcribe("medium") == ["trial", "chip"]
        assert mac.transcribe() == ["chip"]

    def test_a_chip_that_is_not_better_is_not_used(self, mac: Mac) -> None:
        mac.trial = Trial(gain=0.5, same_words=1.0, median_s=0.0, p95_s=0.0)
        assert mac.transcribe() == ["trial", "processor"]
        assert mac.transcribe() == ["processor"]

    def test_a_new_version_gets_a_new_trial(
        self, mac: Mac, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        mac.transcribe()
        monkeypatch.setattr(apple_gpu, "version", lambda _: "99")
        assert mac.transcribe() == ["trial", "chip"]

    def test_a_short_recording_has_no_trial(self, mac: Mac) -> None:
        mac.minutes = 2
        assert mac.transcribe() == ["processor"]
        mac.minutes = 10
        assert mac.transcribe() == ["trial", "chip"]
        mac.minutes = 2
        assert mac.transcribe() == ["chip"]

    def test_without_enough_speech_the_next_recording_tries_again(self, mac: Mac) -> None:
        mac.trial = None
        assert mac.transcribe() == ["trial", "processor"]
        assert mac.transcribe() == ["trial", "processor"]

    def test_a_trial_that_fails_is_an_answer(self, mac: Mac) -> None:
        mac.trial = RuntimeError("MPS device not available")
        assert mac.transcribe() == ["trial", "processor"]
        assert mac.transcribe() == ["processor"]

    def test_a_model_that_is_known_to_fail_is_left_out(self, mac: Mac) -> None:
        assert mac.transcribe("large-v3-turbo") == ["processor"]

    def test_a_damaged_file_with_answers_is_ignored(self, mac: Mac, trendknip_home: Path) -> None:
        mac.transcribe()
        file = trendknip_home / "speech_trials.json"
        for damaged in ("[", "[]", file.read_text().replace("outcome", "other")):
            file.write_text(damaged)
            assert mac.transcribe() == ["trial", "chip"]


class TestFailure:
    def test_an_error_later_on_ends_the_use_of_the_chip(self, mac: Mac) -> None:
        mac.transcribe()
        mac.error = RuntimeError("MPS command buffer failed")
        assert mac.transcribe() == ["chip", "processor"]
        assert mac.transcribe() == ["processor"]

    @pytest.mark.parametrize("texts", [[], WORDS[:50] + ["thank", "you"] * 100])
    def test_strange_text_is_not_used(self, mac: Mac, texts: list[str]) -> None:
        mac.chip = heard(texts)
        assert mac.transcribe() == ["trial", "chip", "processor"]
        # It can be the recording, such as a song.
        assert mac.transcribe() == ["chip", "processor"]

    @pytest.mark.parametrize("during_the_trial", [True, False])
    def test_cancelling_does_not_start_over(self, mac: Mac, during_the_trial: bool) -> None:
        if during_the_trial:
            mac.trial = JobCancelled("stop")
        else:
            mac.error = JobCancelled("stop")
        with pytest.raises(JobCancelled):
            mac.transcribe()
        assert "processor" not in mac.used
        mac.trial, mac.error = GOOD, None
        assert mac.transcribe()[-1] == "chip"


class TestJudge:
    def test_the_same_and_faster(self) -> None:
        trial = judge(heard(WORDS), heard([w.upper() + "," for w in WORDS]), gain=2)
        assert trial == Trial(gain=2, same_words=1.0, median_s=0.0, p95_s=0.0)
        assert trial.outcome == "chip"

    @pytest.mark.parametrize(
        ("chip", "gain", "outcome"),
        [
            (heard(WORDS), 1.1, "slower"),
            (heard(WORDS, late=0.2), 2, "different"),
            (heard(WORDS[:90]), 2, "different"),
            (heard(WORDS + ["more"] * 30), 2, "different"),
            (heard([]), 2, "different"),
        ],
        ids=["hardly faster", "late", "missing words", "extra words", "nothing"],
    )
    def test_not_better(self, chip: Transcript, gain: float, outcome: str) -> None:
        assert judge(heard(WORDS), chip, gain=gain).outcome == outcome


@pytest.mark.parametrize(
    ("accel", "settings", "expected"),
    [
        ("mps", {"use_apple_gpu": True}, AppleGpuEngine),
        ("mps", {}, FasterWhisperEngine),
        ("mps", {"use_apple_gpu": True, "compute_type": "float32"}, FasterWhisperEngine),
        ("cuda", {"use_apple_gpu": True}, FasterWhisperEngine),
        ("cpu", {"use_apple_gpu": True}, FasterWhisperEngine),
    ],
)
def test_only_a_mac_uses_it_and_only_when_asked(
    accel: Any, settings: dict[str, Any], expected: type, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(system, "gpu", lambda: GPUInfo(accel=accel))
    assert type(transcribe._engine(WhisperSettings(**settings))) is expected


class TestProcess:
    def start(self, cancelled: Callable[[], bool] = lambda: False) -> Transcript:
        return apple_gpu.run(Path("a"), Path("m"), "", lambda _: None, cancelled)

    def stand_in(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: str) -> None:
        worker = tmp_path / "worker.py"
        worker.write_text(code)
        monkeypatch.setattr(apple_gpu, "WORKER", worker)

    def test_cancelling_stops_it(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        ready = tmp_path / "ready"
        self.stand_in(
            monkeypatch,
            tmp_path,
            f"import pathlib, time; pathlib.Path({str(ready)!r}).touch(); time.sleep(120)",
        )
        started = time.monotonic()
        with pytest.raises(JobCancelled):
            self.start(ready.exists)
        assert time.monotonic() - started < 60

    def test_a_crash_is_an_error(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        code = "import os, sys; print('driver', file=sys.stderr, flush=True); os.abort()"
        self.stand_in(monkeypatch, tmp_path, code)
        with pytest.raises(RuntimeError, match="driver"):
            self.start()

    @pytest.mark.slow
    @pytest.mark.models
    def test_a_real_model_gives_the_same_result(self, cached_models: Path, tmp_path: Path) -> None:
        raw, audio = tmp_path / "raw.wav", tmp_path / "speech.wav"
        say("The garden is quiet in the early morning. Birds sing in the old tree.", raw)
        ffmpeg.run(["-i", str(raw), "-ar", "16000", "-ac", "1", str(audio)])
        model = cached_models / "tiny"
        events: list[Any] = []

        apart = apple_gpu.run(
            audio,
            model,
            "",
            events.append,
            lambda: False,
            on_ready=lambda: events.append("ready"),
            device="cpu",
            compute_type="int8",
        )

        here = faster_whisper.run(audio, model, "", "cpu", "int8", lambda _: None, lambda: False)
        assert apart == here
        assert apart.words
        assert events[0] == "ready"
        assert events[-1] > 0.5
