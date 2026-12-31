"""Pieces, and the process around the speech recognition."""

from __future__ import annotations

import time
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from spoken import say

from trendknip import system
from trendknip.config import WhisperSettings
from trendknip.errors import JobCancelled
from trendknip.pipeline import ffmpeg
from trendknip.pipeline.engines import faster_whisper, process, windows
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine, Listener
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.system import GPUInfo


class TestPieces:
    def test_filled_up_to_half_a_minute(self) -> None:
        speech = [(0.0, 12.0), (12.5, 20.0), (21.0, 29.0), (29.5, 40.0)]
        assert windows.join(speech) == [(0.0, 29.0), (29.5, 40.0)]

    def test_a_silence_ends_a_piece(self) -> None:
        assert windows.join([(0, 3), (5, 6), (9.1, 11)]) == [(0, 6), (9.1, 11)]

    def test_nothing(self) -> None:
        assert windows.join([]) == []


PREAMBLE = "import json, os, sys, time\ndef send(**e): print(json.dumps(e), flush=True)\n"
WORKING = PREAMBLE + (
    "language, until = sys.argv[5], float(sys.argv[6])\nsend(language=language or 'nl')\n"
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

    def test_an_error_that_stays_is_an_error(self, worker: Any) -> None:
        worker("import sys; sys.exit('ValueError: bad model')")
        with pytest.raises(process.Stopped, match="bad model"):
            transcribe()

    def test_after_a_card_that_fails_the_processor_goes_on_from_there(
        self, worker: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        card = GPUInfo(accel="cuda", supported_compute_types=frozenset({"float16"}))
        monkeypatch.setattr(system, "gpu", lambda: card)
        tried = tmp_path / "tried"
        worker(
            WORKING
            + f"open({str(tried)!r}, 'a').write(f'{{sys.argv[3]}} {{language}} {{until}},')\n"
            "if sys.argv[3] == 'cuda':\n    "
            + heard("een", 0, 30)
            + "    sys.exit('RuntimeError: CUDA failed with error out of memory')\n"
            + heard("twee", 40, 60)
            + "send(done=True)\n"
        )

        found = transcribe()

        assert [word.text for word in found.words] == ["een", "twee"]
        assert [(s.first_word, s.last_word) for s in found.segments] == [(0, 0), (1, 1)]
        assert found.language == "nl"
        assert tried.read_text() == "cuda  0.0,cpu nl 30.0,"

    def test_progress_and_cancelling_during_a_long_piece(self, worker: Any) -> None:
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
        listener._whisper = SimpleNamespace(transcribe=lambda *_, **__: (iter([again]), None))
        found = [segment(**doubt)]
        listener._pieces = SimpleNamespace(transcribe=lambda *_, **__: (iter(found), None))

        # Times are those of the recording.
        assert listener.hear((40.0, 60.0), "nl").words == [Word("beter", 41.0, 42.0)]
        found = [segment()]
        # Never after the end of the piece.
        assert listener.hear((0.0, 30.0), "nl").words == [Word("woord", 1.0, 30.0)]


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

    def test_every_sentence_is_on_its_own_side_of_the_silence(
        self, cached_models: Path, recording: Path
    ) -> None:
        order = process.Order(recording, cached_models / "tiny", "cpu", "int8")
        hearing = process.Hearing(Transcript(model="tiny"))

        words = process.run(order, hearing, lambda _: None, lambda: False).words

        assert hearing.transcript.language == "en"
        second = next(index for index, word in enumerate(words) if word.text.startswith("Bird"))
        assert words[second].start - words[second - 1].end > 8
