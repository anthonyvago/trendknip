"""Pieces, batches, and the process around the speech recognition."""

from __future__ import annotations

import time
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from spoken import say

from trendknip import models, system
from trendknip.config import WhisperSettings
from trendknip.errors import JobCancelled
from trendknip.pipeline import ffmpeg
from trendknip.pipeline.engines import faster_whisper, memory, process, windows
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine, Listener
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.system import GPUInfo

GB = 1024**3


class TestPieces:
    def test_filled_up_to_half_a_minute(self) -> None:
        speech = [(0.0, 12.0), (12.5, 20.0), (21.0, 29.0), (29.5, 40.0)]
        assert windows.join(speech) == [(0.0, 29.0), (29.5, 40.0)]

    def test_a_silence_ends_a_piece(self) -> None:
        assert windows.join([(0, 3), (5, 6), (8.1, 9)]) == [(0, 6), (8.1, 9)]

    def test_nothing(self) -> None:
        assert windows.join([]) == []


class TestBatch:
    @pytest.mark.parametrize(
        ("model", "free_gb", "expected"),
        [("small", 12, 8), ("small", 2.2, 1), ("large-v3", 3, 1), ("small", 0, 1)],
    )
    def test_follows_the_free_memory(
        self, model: str, free_gb: float, expected: int, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(system, "available_memory_bytes", lambda: int(free_gb * GB))
        assert memory.batch_for(model, GPUInfo()) == expected

    def test_a_larger_model_never_gets_a_larger_batch(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for free in range(1, 17):
            monkeypatch.setattr(system, "available_memory_bytes", lambda free=free: free * GB)
            batches = [memory.batch_for(name, GPUInfo()) for name in ("tiny", "small", "large-v3")]
            assert batches == sorted(batches, reverse=True)

    def test_an_nvidia_card_has_memory_of_its_own(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(system, "available_memory_bytes", lambda: 0)
        assert memory.batch_for("large-v3", GPUInfo(accel="cuda", vram_mb=8192)) == 8
        assert memory.batch_for("large-v3", GPUInfo(accel="cuda", vram_mb=4096)) == 1

    def test_every_model_is_known(self) -> None:
        names = {spec.id for spec in models.SPEECH_MODELS}
        assert set(memory.PROCESSOR) == set(memory.CARD) == names

    def test_reads_the_memory_of_this_computer(self) -> None:
        assert 0 < system.available_memory_bytes() <= system.total_memory_bytes()

    def test_reads_the_memory_of_a_mac(self, monkeypatch: pytest.MonkeyPatch) -> None:
        answer = (
            "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
            "Pages free:                               10000.\n"
            "Pages active:                            200000.\n"
            "Pages inactive:                           30000.\n"
            "Pages speculative:                         2000.\n"
            "Pages purgeable:                            500.\n"
        )
        monkeypatch.setattr(
            system.subprocess, "run", lambda *_, **__: SimpleNamespace(stdout=answer)
        )
        assert system._available_on_mac() == 42_500 * 16_384


PREAMBLE = "import json, os, sys, time\ndef send(**e): print(json.dumps(e), flush=True)\n"
WORKING = PREAMBLE + (
    "batch, language, until = int(sys.argv[5]), sys.argv[6], float(sys.argv[7])\n"
    "send(language=language or 'nl')\n"
)


def heard(text: str, start: float, until: float) -> str:
    word = {"text": text, "start": start, "end": start + 1}
    segment = {**word, "first_word": 0, "last_word": 0}
    return f"send(heard={{'words': [{word}], 'segments': [{segment}], 'until_s': {until}}})\n"


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    def use(code: str) -> None:
        file = tmp_path / "worker.py"
        file.write_text(code)
        monkeypatch.setattr(process, "WORKER", file)

    return use


def transcribe(**given: Any) -> Transcript:
    options: dict[str, Any] = {"on_progress": lambda _: None, "cancelled": lambda: False}
    return FasterWhisperEngine().transcribe(
        Path("a.wav"), Path("small"), WhisperSettings(), **options | given
    )


class TestProcess:
    @pytest.fixture(autouse=True)
    def computer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(system, "gpu", lambda: GPUInfo())
        monkeypatch.setattr(system, "available_memory_bytes", lambda: 16 * GB)

    def test_too_little_memory_goes_on_with_smaller_batches(
        self, worker: Any, tmp_path: Path
    ) -> None:
        tried = tmp_path / "tried"
        worker(
            WORKING + f"open({str(tried)!r}, 'a').write(f'{{batch}} {{language}} {{until}},')\n"
            "if until == 0:\n    "
            + heard("een", 0, 30)
            + "    sys.exit('RuntimeError: mkl_malloc: failed to allocate memory')\n"
            "if batch > 1: os.kill(os.getpid(), 9)\n" + heard("twee", 40, 60) + "send(done=True)\n"
        )

        found = transcribe()

        assert [word.text for word in found.words] == ["een", "twee"]
        assert [(s.first_word, s.last_word) for s in found.segments] == [(0, 0), (1, 1)]
        assert found.language == "nl"
        assert tried.read_text() == "8  0.0,4 nl 30.0,2 nl 30.0,1 nl 30.0,"

    def test_an_error_that_stays_is_an_error(self, worker: Any) -> None:
        worker("import sys; sys.exit('ValueError: bad model')")
        with pytest.raises(process.Stopped, match="bad model"):
            transcribe()

    def test_a_card_without_memory_tries_less_before_the_processor(
        self, worker: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        card = GPUInfo(accel="cuda", vram_mb=8192, supported_compute_types=frozenset({"float16"}))
        monkeypatch.setattr(system, "gpu", lambda: card)
        tried = tmp_path / "tried"
        worker(
            WORKING + f"open({str(tried)!r}, 'a').write(f'{{sys.argv[3]}} {{batch}},')\n"
            "if sys.argv[3] == 'cuda' and until == 0:\n    "
            + heard("een", 0, 30)
            + "    sys.exit('RuntimeError: CUDA failed with error out of memory')\n"
            "if sys.argv[3] == 'cuda': sys.exit('RuntimeError: cublas64_12.dll is not found')\n"
            + heard("twee", 40, 60)
            + "send(done=True)\n"
        )

        assert [word.text for word in transcribe().words] == ["een", "twee"]
        assert tried.read_text() == "cuda 8,cuda 4,cpu 8,"

    def test_progress_and_cancelling_during_a_long_batch(self, worker: Any) -> None:
        worker(
            WORKING + "send(start={'fraction': 0.0, 'until': 0.8, 'speech_s': 10})\ntime.sleep(60)"
        )
        seen: list[tuple[float, float]] = []
        asked: list[float] = []

        def cancelled() -> bool:
            if len(seen) >= 3 and not asked:
                asked.append(time.monotonic())
            return bool(asked)

        with pytest.raises(JobCancelled):
            transcribe(
                on_progress=lambda f: seen.append((time.monotonic(), f)), cancelled=cancelled
            )

        assert time.monotonic() - asked[0] < 2
        values = [value for _, value in seen]
        assert values == sorted(values)
        assert 0 < values[1] < values[2] < 0.8
        assert all(b[0] - a[0] < 3 for a, b in zip(seen, seen[1:], strict=False))


def segment(**values: Any) -> SimpleNamespace:
    word = SimpleNamespace(word=" woord", start=1.0, end=99.0)
    plain = {"words": [word], "text": " woord", "compression_ratio": 1.0, "avg_logprob": -0.3}
    return SimpleNamespace(**plain | values)


class TestDoubt:
    @pytest.mark.parametrize("doubt", [{"compression_ratio": 3.0}, {"avg_logprob": -1.4}])
    def test_a_loop_or_a_guess_is_heard_again(self, doubt: dict[str, float]) -> None:
        again = segment(words=[SimpleNamespace(word=" beter", start=1.0, end=2.0)])
        listener = object.__new__(Listener)
        listener._samples = np.zeros(100 * windows.RATE, dtype=np.float32)
        listener._whisper = SimpleNamespace(
            frames_per_second=100, transcribe=lambda *_, **__: (iter([again]), None)
        )
        found = [segment(seek=0, **doubt), segment(seek=4000)]
        listener._batches = SimpleNamespace(transcribe=lambda *_, **__: (iter(found), None))

        result = listener.hear([(0.0, 30.0), (40.0, 60.0)], "nl")

        # Times are those of the recording, and never after the end of the piece.
        assert result.words == [Word("beter", 1.0, 2.0), Word("woord", 1.0, 60.0)]


@pytest.mark.slow
@pytest.mark.models
class TestRealModel:
    @pytest.fixture(scope="class")
    def recording(self, tmp_path_factory: pytest.TempPathFactory) -> Path:
        """Two sentences with nine seconds of silence between them."""
        folder = tmp_path_factory.mktemp("speech")
        parts = []
        for index, text in enumerate(
            ["The garden is quiet in the early morning.", "Birds sing in the old tree."]
        ):
            raw, clean = folder / f"raw{index}.wav", folder / f"{index}.wav"
            say(text, raw)
            ffmpeg.run(["-i", str(raw), "-ar", "16000", "-ac", "1", str(clean)])
            parts.append(faster_whisper.load_audio(clean))
        samples = np.concatenate([parts[0], np.zeros(9 * windows.RATE, np.float32), parts[1]])
        file = folder / "speech.wav"
        with wave.open(str(file), "wb") as out:
            out.setparams((1, 2, windows.RATE, 0, "NONE", ""))
            out.writeframes((samples * 32767).astype("<i2").tobytes())
        return file

    def test_batches_give_the_same_words_and_times(
        self, cached_models: Path, recording: Path
    ) -> None:
        def run(batch: int) -> Transcript:
            order = process.Order(recording, cached_models / "tiny", "cpu", "int8", batch)
            hearing = process.Hearing(Transcript(model="tiny"))
            return process.run(order, hearing, lambda _: None, lambda: False)

        together, one_by_one = run(4), run(1)

        assert [word.text for word in together.words] == [word.text for word in one_by_one.words]
        assert together.language == "en"
        second = next(word for word in together.words if word.text.startswith("Bird"))
        before = together.words[together.words.index(second) - 1]
        # Each sentence on its own side of the silence.
        assert second.start - before.end > 8
        for a, b in zip(together.words, one_by_one.words, strict=True):
            assert abs(a.start - b.start) < 0.1
