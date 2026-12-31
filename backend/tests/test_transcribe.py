"""Subtitles, the choice of processor, and progress around the speech engine."""

from __future__ import annotations

from pathlib import Path

import pytest

from trendknip import models, system
from trendknip.config import WhisperSettings
from trendknip.errors import JobCancelled, JobError
from trendknip.pipeline import transcribe
from trendknip.pipeline.engines import faster_whisper
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.system import GPUInfo


def srt(tmp_path: Path, content: str | bytes) -> Path:
    path = tmp_path / "subtitles.srt"
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return path


class TestSubtitles:
    def test_words_share_the_time_of_their_line(self, tmp_path: Path) -> None:
        path = srt(tmp_path, "1\n00:00:01,000 --> 00:00:03,000\nab cdefgh\n")
        transcript = transcribe.load_subtitles(path)
        assert transcript.words == [Word("ab", 1.0, 1.5), Word("cdefgh", 1.5, 3.0)]
        assert transcript.source == "subtitles"

    def test_markup_and_sounds_are_removed(self, tmp_path: Path) -> None:
        path = srt(
            tmp_path,
            "1\n00:00:01,000 --> 00:00:03,000\n"
            '<font color="red"><i>Hallo</i></font> {\\an8}daar\n- [muziek] Dag ♪\n',
        )
        assert transcribe.load_subtitles(path).text == "Hallo daar Dag"

    def test_overlapping_lines_do_not_run_backwards(self, tmp_path: Path) -> None:
        path = srt(
            tmp_path,
            "2\n00:00:02,000 --> 00:00:04,000\nc d\n\n1\n00:00:00,000 --> 00:00:03,000\na b\n",
        )
        words = transcribe.load_subtitles(path).words
        assert [word.text for word in words] == ["a", "b", "c", "d"]
        assert words[1].end <= words[2].start

    def test_lines_after_the_end_of_the_video_are_dropped(self, tmp_path: Path) -> None:
        path = srt(
            tmp_path,
            "1\n00:00:00,000 --> 00:00:03,000\na\n\n2\n00:01:00,000 --> 00:01:03,000\nb\n",
        )
        assert transcribe.load_subtitles(path, duration_s=10).text == "a"

    def test_old_windows_encoding(self, tmp_path: Path) -> None:
        path = srt(tmp_path, "1\n00:00:01,000 --> 00:00:03,000\ncafé\n".encode("cp1252"))
        assert transcribe.load_subtitles(path).text == "café"

    @pytest.mark.parametrize(
        "content",
        ["", "not a subtitle file", "1\n00:00:01,000 --> 00:00:03,000\n[muziek]\n", b"\x00\xff"],
    )
    def test_without_text_the_file_is_refused(self, tmp_path: Path, content: str | bytes) -> None:
        with pytest.raises(JobError) as caught:
            transcribe.load_subtitles(srt(tmp_path, content))
        assert caught.value.code == "bad_subtitles"

    def test_a_missing_file_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(JobError):
            transcribe.load_subtitles(tmp_path / "gone.srt")


class FakeEngine:
    def __init__(self, *words: Word) -> None:
        self.words = list(words)

    def transcribe(self, audio, model, settings, *, on_progress, cancelled) -> Transcript:
        on_progress(0.5)
        return Transcript(words=self.words)


def run(model: str = "tiny") -> tuple[Transcript, list[tuple[float, str]]]:
    seen: list = []
    transcript = transcribe.transcribe(
        Path("audio.wav"),
        WhisperSettings(model=model),
        on_progress=lambda fraction, detail: seen.append((fraction, detail)),
        cancelled=lambda: False,
    )
    return transcript, seen


class TestStage:
    @pytest.fixture(autouse=True)
    def engine(self, monkeypatch: pytest.MonkeyPatch) -> FakeEngine:
        engine = FakeEngine(Word("a", 0, 1))
        monkeypatch.setattr(models, "is_installed", lambda _: True)
        monkeypatch.setattr(transcribe, "_engine", lambda _: engine)
        return engine

    def test_progress_with_an_installed_model(self) -> None:
        _, seen = run()
        assert seen == [(0.0, None), (0.5, None)]

    def test_progress_includes_the_download(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def ensure(model_id, *, on_progress, cancelled) -> Path:
            on_progress(0.5)
            return Path(model_id)

        monkeypatch.setattr(models, "is_installed", lambda _: False)
        monkeypatch.setattr(models, "ensure", ensure)
        _, seen = run()
        assert seen == [(0.15, "model_download"), (0.3, None), (pytest.approx(0.65), None)]

    def test_silence_is_reported(self, engine: FakeEngine) -> None:
        engine.words = []
        with pytest.raises(JobError) as caught:
            run()
        assert caught.value.code == "no_speech"

    @pytest.mark.parametrize("model", ["huge", "", "../../etc", "face_landmarker"])
    def test_unknown_models(self, model: str) -> None:
        with pytest.raises(JobError) as caught:
            run(model)
        assert caught.value.code == "model_missing"

    def test_times_never_run_backwards(self, engine: FakeEngine) -> None:
        engine.words = [Word("a", 1.0, 1.5), Word("b", 0.9, 0.8), Word("c", 2.0, 2.5)]
        transcript, _ = run()
        starts = [word.start for word in transcript.words]
        assert starts == sorted(starts)
        assert all(word.end >= word.start for word in transcript.words)


class TestProcessorFallback:
    @pytest.fixture
    def devices(self, monkeypatch: pytest.MonkeyPatch) -> list[str]:
        """The devices tried on a computer whose GPU fails while running."""
        tried: list[str] = []

        def fake_run(audio, model, language, device, compute_type, on_progress, cancelled):
            tried.append(device)
            if device == "cuda":
                raise RuntimeError("Library libcudnn.so is not found or cannot be loaded")
            return Transcript(words=[Word("a", 0, 1)])

        gpu = GPUInfo(accel="cuda", supported_compute_types=frozenset({"float16", "int8"}))
        monkeypatch.setattr(system, "gpu", lambda: gpu)
        monkeypatch.setattr(faster_whisper, "run", fake_run)
        return tried

    def _transcribe(self, **settings: bool) -> None:
        FasterWhisperEngine().transcribe(
            Path("a.wav"),
            Path("m"),
            WhisperSettings(**settings),
            on_progress=lambda _: None,
            cancelled=lambda: False,
        )

    def test_a_failing_gpu_falls_back_to_the_processor(self, devices: list[str]) -> None:
        self._transcribe()
        assert devices == ["cuda", "cpu"]

    def test_the_gpu_can_be_turned_off(self, devices: list[str]) -> None:
        self._transcribe(use_gpu=False)
        assert devices == ["cpu"]

    def test_cancelling_does_not_start_over(
        self, devices: list[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def cancelled(*_: object) -> Transcript:
            devices.append("cancelled")
            raise JobCancelled("stop")

        monkeypatch.setattr(faster_whisper, "run", cancelled)
        with pytest.raises(JobCancelled):
            self._transcribe()
        assert devices == ["cancelled"]
