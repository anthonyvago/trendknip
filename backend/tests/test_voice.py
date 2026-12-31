"""The user's own voice: where it goes, how it sounds, and how it is kept."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import frame_at, loudness_of, make_video, run_ffmpeg, samples_of, write_wav

from trendknip import app as app_module
from trendknip import files, paths, recordings
from trendknip.db import store
from trendknip.db.models import Clip, Job, VoicePart, new_id
from trendknip.errors import JobError
from trendknip.jobs.exports import render_clip
from trendknip.pipeline import encoders, ffmpeg, safe_area, transcribe, voice
from trendknip.pipeline.reframe import FaceDetectionUnavailable
from trendknip.pipeline.reframe.croppath import CropPath
from trendknip.pipeline.timeline import Cut, Timeline
from trendknip.pipeline.transcript import Transcript, Word

#: Also read by the interface, in ``features/editor/voice/layout.test.ts``.
CASES = json.loads((Path(__file__).parent / "data" / "voice.json").read_text())
RATE = 48_000


def parts_of(items: list[list[Any]]) -> list[VoicePart]:
    return [VoicePart(str(i), place, length, at) for i, (place, at, length) in enumerate(items)]


class TestRules:
    @pytest.mark.parametrize("case", CASES["place"], ids=lambda case: case["name"])
    def test_places(self, case: dict) -> None:
        parts = parts_of(case["parts"])
        line = case["timeline"]
        cuts = [Cut(*cut) for cut in line["cuts"]]
        timeline = Timeline(line["start_s"], line["end_s"], cuts, voice.intro_length(parts))

        placed = voice.place(timeline, parts)

        assert timeline.duration_s == pytest.approx(case["duration_s"])
        assert [[int(p.part.recording), p.start_s, p.end_s] for p in placed] == [
            pytest.approx(item) for item in case["placed"]
        ]

    def test_gain(self) -> None:
        for time_s, gain in CASES["gain"]["at"]:
            assert voice.gain_at(CASES["gain"]["comments"], time_s) == pytest.approx(gain), time_s

    def test_captions(self) -> None:
        case = CASES["captions"]
        own = case["voice"]
        spoken = voice.Spoken(
            own["start_s"], own["end_s"], Path("x"), [Word(*word) for word in own["words"]]
        )

        found = voice.with_voice([Word(*word) for word in case["words"]], [spoken])

        assert [[w.text, w.start, w.end] for w in found] == [
            [text, pytest.approx(start), pytest.approx(end)] for text, start, end in case["result"]
        ]


def mixed(
    clip: np.ndarray, voices: list[tuple[np.ndarray, float]], intro_s: float, **options: int
) -> np.ndarray:
    return np.concatenate(list(voice.mix(clip, voices, intro_s, RATE, **options)))


class TestMix:
    def test_the_size_of_the_pieces_changes_nothing(self) -> None:
        noise = np.random.default_rng(3).normal(0, 0.2, (9 * RATE, 2)).astype(np.float32)
        voices = [(noise[:RATE], 0), (noise[: 2 * RATE], 2), (noise[:300], 4.3), (noise, 5)]

        whole = mixed(noise[: 7 * RATE], voices, 1, piece=100 * RATE)

        for piece in (331, 48_000):
            assert np.array_equal(mixed(noise[: 7 * RATE], voices, 1, piece=piece), whole)

    def test_the_gain_is_the_same_as_in_the_preview(self) -> None:
        clip = np.ones((10 * RATE, 2), np.float32)
        silent = [
            (np.zeros((round(s * RATE), 2), np.float32), at) for at, s in [(4, 2), (6.2, 1.8)]
        ]

        result = mixed(clip, silent, 0)

        for time_s, gain in CASES["gain"]["at"]:
            assert result[round(time_s * RATE), 0] == pytest.approx(gain, abs=1e-3), time_s

    def test_an_introduction_does_not_turn_the_clip_down(self) -> None:
        clip = np.ones((2 * RATE, 2), np.float32)
        intro = np.full((RATE, 2), 0.5, np.float32)

        result = mixed(clip, [(intro, 0)], 1)

        assert len(result) == 3 * RATE
        assert result[RATE // 2, 0] == pytest.approx(0.5)
        assert result[RATE + round(0.02 * RATE), 0] == 1

    def test_no_clicks(self) -> None:
        """Sound that would jump at every edge: both sides are at their loudest there."""
        clip = np.full((6 * RATE, 2), 0.4, np.float32)
        sound = np.full((2 * RATE, 2), -0.4, np.float32)

        result = mixed(clip, [(sound, 0), (sound, 3), (sound, 7)], 2)

        assert len(result) == 8 * RATE  # the last one goes on after the clip, and is cut
        assert np.abs(np.diff(result[:, 0])).max() < 0.005


class TestSilence:
    def test_both_ends_go(self) -> None:
        sound = np.random.default_rng(1).normal(0, 0.0003, (6 * RATE, 2)).astype(np.float32)
        sound[2 * RATE : 4 * RATE] += 0.2 * np.sin(np.arange(2 * RATE) / 30)[:, None]

        kept = recordings.without_silence(sound)

        assert len(kept) / RATE == pytest.approx(2.35, abs=0.03)

    def test_one_word_in_a_long_silence(self) -> None:
        sound = np.zeros((60 * RATE, 2), np.float32)
        sound[30 * RATE : 31 * RATE] = 0.1

        assert len(recordings.without_silence(sound)) / RATE == pytest.approx(1.35, abs=0.03)

    @pytest.mark.parametrize("length", [0, 100, RATE])
    def test_only_noise(self, length: int) -> None:
        assert not len(recordings.without_silence(np.full((length, 2), 0.0005, np.float32)))


# --------------------------------------------------------------------------
# Through the API
# --------------------------------------------------------------------------


@pytest.fixture
def said(monkeypatch: pytest.MonkeyPatch) -> list[Word]:
    """What the speech recognition hears in every recording."""
    words = [Word("mijn", 0.2, 0.6), Word("stem.", 0.7, 1.2)]
    monkeypatch.setattr(transcribe, "transcribe", lambda *_, **__: Transcript(words=words))
    return words


@pytest.fixture
def client(
    trendknip_home: Path, monkeypatch: pytest.MonkeyPatch, said: list[Word]
) -> Iterator[TestClient]:
    def no_faces(*_: object, **__: object):
        raise FaceDetectionUnavailable("not in this test")

    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    monkeypatch.setattr("trendknip.pipeline.reframe.sample_faces", no_faces)
    monkeypatch.setattr(encoders, "hardware_encoder", lambda: None)
    fast = encoders.Encoder("libx264", ("-preset", "ultrafast", "-crf", "{q}"))
    monkeypatch.setattr(encoders, "SOFTWARE", fast)
    with make_client() as test_client:
        yield test_client


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A counter in the picture and a tone of 440 Hz."""
    return make_video(tmp_path_factory.mktemp("media") / "video.mp4", size="640x360", duration_s=12)


@pytest.fixture
def clip(client: TestClient, video: Path) -> Clip:
    """From 2 to 8 seconds, with a word every second."""
    source = client.post("/api/sources/import", json={"path": str(video)}).json()
    job = store.create_job(Job(id=new_id(), source_id=source["id"], status="done"))
    words = [Word(f"woord{i}", float(i), i + 0.8) for i in range(12)]
    Transcript(words=words).save(paths.job_work_dir(job.id) / "transcript.json")
    made = Clip(
        id=new_id(),
        job_id=job.id,
        rank=1,
        start_s=2.0,
        end_s=8.0,
        start_word=2,
        end_word=7,
        title="Clip",
        provider="quick",
    )
    store.replace_clips(job.id, [made])
    # Without faces an automatic frame would not count as what was asked for.
    client.patch(f"/api/clips/{made.id}", json={"framing": {"mode": "center"}})
    return made


def tone(path: Path, seconds: float = 2, *, volume: float = 0.1, hertz: int = 1000) -> Path:
    times = np.arange(round(seconds * RATE)) / RATE
    write_wav(path, volume * np.sin(2 * math.pi * hertz * times), rate=RATE)
    return path


@pytest.fixture
def recorded(client: TestClient, clip: Clip, tmp_path: Path) -> dict[str, Any]:
    response = client.post(
        f"/api/jobs/{clip.job_id}/voice", json={"path": str(tone(tmp_path / "stem.wav"))}
    )
    assert response.status_code == 201, response.text
    return response.json()


def use(client: TestClient, clip: Clip, *parts: dict[str, Any], **more: Any) -> dict[str, Any]:
    response = client.patch(f"/api/clips/{clip.id}", json={"voice": {"parts": parts, **more}})
    assert response.status_code == 200, response.text
    return response.json()


def level_at(samples: np.ndarray, hertz: int, from_s: float, to_s: float) -> float:
    """How loud one tone is in a part of the sound, as an amplitude."""
    part = samples[round(from_s * RATE) : round(to_s * RATE)]
    wave = np.exp(-2j * math.pi * hertz * np.arange(part.size) / RATE)
    return 2 * abs(np.mean(part * wave))


class TestRecordings:
    def test_a_file(self, client: TestClient, clip: Clip, recorded: dict[str, Any]) -> None:
        assert recorded["duration_s"] == pytest.approx(2, abs=0.05)
        assert [word["text"] for word in recorded["words"]] == ["mijn", "stem."]
        assert recorded["words_error"] is None

        (listed,) = client.get(f"/api/jobs/{clip.job_id}/voice").json()
        assert listed["id"] == recorded["id"]
        sound = client.get(listed["url"], headers={"Range": "bytes=0-3"})
        assert (sound.status_code, sound.content) == (206, b"RIFF")
        kept = recordings.sound_of(clip.job_id, recorded["id"])
        assert kept
        assert loudness_of(kept) == pytest.approx(-14, abs=1)

    @pytest.mark.parametrize(
        ("name", "options"),
        [
            # What MediaRecorder makes in WebView2 and in WKWebView.
            ("recording.webm", ("-c:a", "libopus")),
            ("recording.mp4", ("-c:a", "aac", "-movflags", "frag_keyframe+empty_moov")),
            ("recording.mp3", ()),
        ],
    )
    def test_an_upload(
        self, client: TestClient, clip: Clip, tmp_path: Path, name: str, options: tuple[str, ...]
    ) -> None:
        file = tmp_path / name
        run_ffmpeg("-i", str(tone(tmp_path / "in.wav")), "-ac", "1", *options, str(file))

        response = client.post(
            f"/api/jobs/{clip.job_id}/voice/upload", files={"file": (name, file.read_bytes())}
        )

        assert response.status_code == 201, response.text
        assert response.json()["duration_s"] == pytest.approx(2, abs=0.1)

    @pytest.mark.parametrize(
        ("make", "code"),
        [
            (lambda path: tone(path, 130), "voice_too_long"),
            (lambda path: tone(path, 3, volume=0.0004), "voice_silent"),
            (lambda path: tone(path, 0.1), "voice_silent"),
            (lambda path: path.write_text("#EXTM3U\n/etc/passwd\n"), "unreadable_media"),
            (
                lambda path: run_ffmpeg(
                    *("-f", "lavfi", "-i", "color=s=64x64:d=1", "-f", "mp4", str(path))
                ),
                "no_audio",
            ),
        ],
    )
    def test_refused(
        self,
        client: TestClient,
        clip: Clip,
        tmp_path: Path,
        make: Callable[[Path], object],
        code: str,
    ) -> None:
        make(tmp_path / "in.wav")

        response = client.post(
            f"/api/jobs/{clip.job_id}/voice", json={"path": str(tmp_path / "in.wav")}
        )

        assert (response.status_code, response.json()["detail"]["code"]) == (422, code)
        assert client.get(f"/api/jobs/{clip.job_id}/voice").json() == []

    def test_unknown_places(self, client: TestClient, clip: Clip, tmp_path: Path) -> None:
        path = {"path": str(tone(tmp_path / "in.wav"))}
        assert client.post("/api/jobs/nope/voice", json=path).status_code == 404
        gone = client.post(f"/api/jobs/{clip.job_id}/voice", json={"path": "/nope.wav"})
        assert gone.json()["detail"]["code"] == "file_missing"
        assert client.get(f"/media/voice/{clip.job_id}/0123456789abcdef").status_code == 403
        assert recordings.sound_of(clip.job_id, "../transcript") is None

    def test_without_words(
        self, client: TestClient, clip: Clip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def fail(*_: object, **__: object) -> Transcript:
            raise JobError(codes.pop(0), "failed")

        codes = ["model_download_failed", "no_speech"]
        works = transcribe.transcribe
        monkeypatch.setattr(transcribe, "transcribe", fail)
        url = f"/api/jobs/{clip.job_id}/voice"
        path = {"path": str(tone(tmp_path / "in.wav"))}

        first = client.post(url, json=path).json()
        silent = client.post(url, json=path).json()

        assert (first["words"], first["words_error"]) == ([], "model_download_failed")
        assert (silent["words"], silent["words_error"]) == ([], None)
        monkeypatch.setattr(transcribe, "transcribe", works)
        again = client.post(f"{url}/{first['id']}/transcribe").json()
        assert (len(again["words"]), again["words_error"]) == (2, None)
        assert again["duration_s"] == first["duration_s"]
        # Another one, so an export without its captions is outdated.
        assert again["id"] not in (first["id"], silent["id"])
        assert client.get(again["url"]).status_code == 200

    def test_unused_ones_go_after_a_day(
        self, client: TestClient, clip: Clip, tmp_path: Path, recorded: dict[str, Any]
    ) -> None:
        url = f"/api/jobs/{clip.job_id}/voice"
        path = {"path": str(tone(tmp_path / "in.wav"))}
        old, new = (client.post(url, json=path).json()["id"] for _ in range(2))
        use(client, clip, {"recording": recorded["id"], "place": "before"})
        long_ago = time.time() - 2 * recordings.KEEP_UNUSED_S
        for name in (old, recorded["id"]):
            for file in paths.job_work_dir(clip.job_id).glob(f"voice/{name}.*"):
                os.utime(file, (long_ago, long_ago))

        recordings.remove_unused()

        left = {item["id"] for item in client.get(url).json()}
        assert left == {recorded["id"], new}

    @pytest.mark.parametrize("again", [False, True])
    def test_a_project_that_goes_while_it_is_written_down(
        self,
        client: TestClient,
        clip: Clip,
        tmp_path: Path,
        recorded: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
        again: bool,
    ) -> None:
        job = store.get_job(clip.job_id)
        assert job

        def delete_meanwhile(*_: object, **__: object) -> Transcript:
            assert client.delete(f"/api/sources/{job.source_id}").status_code == 204
            return Transcript(words=[Word("geheim", 0, 1)])

        monkeypatch.setattr(transcribe, "transcribe", delete_meanwhile)
        url = f"/api/jobs/{clip.job_id}/voice"

        if again:
            response = client.post(f"{url}/{recorded['id']}/transcribe")
        else:
            response = client.post(url, json={"path": str(tone(tmp_path / "in.wav"))})

        assert (response.status_code, response.json()["detail"]["code"]) == (404, "media_missing")
        assert list(paths.work_dir().iterdir()) == []

    def test_deleting_waits_for_a_file_that_is_being_put_away(
        self, client: TestClient, clip: Clip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The project goes between the check and the writing: then it has to wait."""
        job = store.get_job(clip.job_id)
        assert job
        deleting: list[threading.Thread] = []
        still_there: list[bool] = []
        move = files.replace

        def slowly(source: Path, destination: Path) -> None:
            if destination.parent.name == "voice" and not deleting:
                url = f"/api/sources/{job.source_id}"
                deleting.append(threading.Thread(target=client.delete, args=(url,)))
                deleting[0].start()
                time.sleep(0.5)
                still_there.append(store.get_job(job.id) is not None)
            move(source, destination)

        monkeypatch.setattr(files, "replace", slowly)
        path = {"path": str(tone(tmp_path / "in.wav"))}

        client.post(f"/api/jobs/{clip.job_id}/voice", json=path)

        deleting[0].join()
        assert still_there == [True]
        assert store.get_job(job.id) is None
        assert not paths.job_work_dir(job.id).exists()

    def test_a_recording_that_goes_while_it_is_written_down(
        self, client: TestClient, clip: Clip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        folder = paths.job_work_dir(clip.job_id) / "voice"

        def remove_meanwhile(*_: object, **__: object) -> Transcript:
            for file in folder.iterdir():
                file.unlink()
            return Transcript(words=[Word("geheim", 0, 1)])

        monkeypatch.setattr(transcribe, "transcribe", remove_meanwhile)
        path = {"path": str(tone(tmp_path / "in.wav"))}

        response = client.post(f"/api/jobs/{clip.job_id}/voice", json=path)

        assert response.json()["detail"]["code"] == "media_missing"
        assert list(folder.iterdir()) == []

    def test_they_go_with_the_project(
        self, client: TestClient, clip: Clip, recorded: dict[str, Any]
    ) -> None:
        sound = recordings.sound_of(clip.job_id, recorded["id"])
        job = store.get_job(clip.job_id)
        assert sound
        assert job

        assert client.delete(f"/api/sources/{job.source_id}").status_code == 204

        assert not sound.parent.exists()


class TestClips:
    def test_saving(self, client: TestClient, clip: Clip, recorded: dict[str, Any]) -> None:
        own = {"recording": recorded["id"], "duration_s": 99}
        saved = use(
            client,
            clip,
            {**own, "place": "before", "at_s": 5},
            {**own, "place": "over", "at_s": 4, "word_edits": {"0": "onze", "1": "stem."}},
            script="Lees dit voor",
        )

        assert saved["voice"] == {
            "parts": [
                {
                    "recording": recorded["id"],
                    "place": "before",
                    "duration_s": recorded["duration_s"],
                    "at_s": 0,
                    "word_edits": {},
                },
                {
                    "recording": recorded["id"],
                    "place": "over",
                    "duration_s": recorded["duration_s"],
                    "at_s": 4,
                    "word_edits": {"0": "onze"},
                },
            ],
            "script": "Lees dit voor",
        }
        assert saved["duration_s"] == pytest.approx(6 + recorded["duration_s"])
        # Another change leaves it alone.
        other = client.patch(f"/api/clips/{clip.id}", json={"ratio": "1:1"}).json()
        assert other["voice"] == saved["voice"]

    def test_an_unknown_recording(self, client: TestClient, clip: Clip) -> None:
        for name in ("0123456789abcdef", "../../secret"):
            part = {"recording": name, "place": "before"}
            response = client.patch(f"/api/clips/{clip.id}", json={"voice": {"parts": [part]}})
            assert response.json()["detail"]["code"] == "voice_missing"

    def test_an_export_is_outdated_only_when_the_voice_changes(
        self, client: TestClient, clip: Clip, recorded: dict[str, Any]
    ) -> None:
        def current() -> list[bool]:
            exports = client.get(f"/api/clips/{clip.id}").json()["exports"]
            return [export["is_current"] for export in exports]

        part = {"recording": recorded["id"], "place": "over", "at_s": 4}
        render_clip(clip.id)
        # Neither a text to read out nor a comment outside the clip changes anything.
        use(client, clip, {**part, "at_s": 11}, script="tekst")
        assert current() == [True]
        for change in ({}, {"at_s": 5}, {"word_edits": {"0": "x"}}, {"place": "before"}):
            use(client, clip, {**part, **change})
            assert current() == [False], change


@pytest.mark.slow
class TestExport:
    def test_an_introduction(
        self, client: TestClient, clip: Clip, recorded: dict[str, Any], tmp_path: Path
    ) -> None:
        plain = Path(render_clip(clip.id).path)
        client.put("/api/settings", json={"export": {"write_srt": True}})
        use(client, clip, {"recording": recorded["id"], "place": "before"})

        result = Path(render_clip(clip.id).path)

        length = recorded["duration_s"]
        assert ffmpeg.probe(result).duration_s == pytest.approx(6 + length, abs=0.05)
        # Below the captions the picture stands still, and then plays as without a voice.
        rows = slice(1600, 1900)
        first = frame_at(plain, 0)[rows]
        for moment in (0, 1, length - 0.1):
            assert np.abs(frame_at(result, moment)[rows] - first).mean() < 3, moment
        for moment in (1.0, 5.0):
            moved = frame_at(result, length + moment + 0.01)[rows]
            assert np.abs(moved - frame_at(plain, moment + 0.01)[rows]).mean() < 3, moment

        sound = samples_of(result)
        assert level_at(sound, 1000, 0.2, 1.8) > 0.1
        assert level_at(sound, 440, 0.2, 1.8) < 0.002
        assert level_at(sound, 440, length + 0.2, length + 5) > 0.1
        assert level_at(sound, 1000, length + 0.2, length + 5) < 0.002
        assert loudness_of(result) == pytest.approx(-14, abs=1)
        assert np.abs(sound).max() <= 1

        captions = result.with_suffix(".srt").read_text(encoding="utf-8")
        assert "00:00:00,200 --> 00:00:01,200\nmijn stem." in captions
        assert "woord2" in captions.split("\n\n")[1]

    def test_a_comment(self, client: TestClient, clip: Clip, recorded: dict[str, Any]) -> None:
        client.put("/api/settings", json={"export": {"write_srt": True}})
        use(client, clip, {"recording": recorded["id"], "place": "over", "at_s": 4})

        result = Path(render_clip(clip.id).path)

        assert ffmpeg.probe(result).duration_s == pytest.approx(6, abs=0.05)
        sound = samples_of(result)
        before, during = level_at(sound, 440, 0.2, 1.7), level_at(sound, 440, 2.1, 3.9)
        assert 20 * math.log10(during / before) == pytest.approx(-18, abs=0.5)
        assert level_at(sound, 440, 4.4, 5.8) == pytest.approx(before, rel=0.05)
        assert level_at(sound, 1000, 2.1, 3.9) > 0.1
        assert loudness_of(result) == pytest.approx(-14, abs=1)
        captions = result.with_suffix(".srt").read_text(encoding="utf-8")
        assert [word for word in ("woord3", "woord4", "woord5", "woord6") if word in captions] == [
            "woord3",
            "woord6",
        ]
        assert "00:00:02,200 --> 00:00:03,200\nmijn stem." in captions

    def test_a_soft_clip_and_a_loud_voice(
        self, client: TestClient, clip: Clip, tmp_path: Path
    ) -> None:
        """Noise has high peaks: nothing may clip, and the whole keeps its loudness."""
        noise = np.random.default_rng(2).normal(0, 0.5, 3 * RATE)
        write_wav(tmp_path / "loud.wav", noise, rate=RATE)
        url = f"/api/jobs/{clip.job_id}/voice"
        loud = client.post(url, json={"path": str(tmp_path / "loud.wav")}).json()
        own = {"recording": loud["id"]}
        use(client, clip, {**own, "place": "before"}, {**own, "place": "over", "at_s": 3})

        result = Path(render_clip(clip.id).path)

        assert loudness_of(result) == pytest.approx(-14, abs=1)
        assert np.abs(samples_of(result)).max() <= 1

    def test_a_recording_that_disappeared(
        self, client: TestClient, clip: Clip, recorded: dict[str, Any]
    ) -> None:
        use(client, clip, {"recording": recorded["id"], "place": "before"})
        sound = recordings.sound_of(clip.job_id, recorded["id"])
        assert sound
        sound.unlink()

        task = client.post(f"/api/clips/{clip.id}/export").json()
        for _ in range(100):
            (task,) = client.get("/api/exports/tasks").json()
            if task["status"] == "failed":
                break
            time.sleep(0.05)

        assert task["error_code"] == "voice_missing"


FACE = (0.45, 0.70)


def text_at(video: Path, seconds: float) -> list[tuple[float, float]]:
    """The heights with letters on a plain background, as fractions, from the top."""
    frame = frame_at(video, seconds)
    lines = np.flatnonzero((frame.min(axis=2) > 180).any(axis=1))
    # Lines of one caption stand closer together than this.
    parts = np.split(lines, np.flatnonzero(np.diff(lines) > 100) + 1) if lines.size else []
    return [(part[0] / frame.shape[0], part[-1] / frame.shape[0]) for part in parts]


@pytest.mark.slow
class TestPicture:
    """The text on the screen, the captions, and a face, while the still picture shows."""

    @pytest.fixture(autouse=True)
    def plain_picture(self, monkeypatch: pytest.MonkeyPatch, said: list[Word]) -> None:
        path = CropPath(source_width=640, source_height=360, faces=FACE)
        monkeypatch.setattr("trendknip.jobs.exports.crop_path_for", lambda *_, **__: path)

    def export(self, client: TestClient, clip: Clip, recorded: dict[str, Any], show: str) -> Path:
        use(client, clip, {"recording": recorded["id"], "place": "before"})
        card = {"show": show, "text": "Dit hing boven de wc"}
        assert client.patch(f"/api/clips/{clip.id}", json={"title_card": card}).is_success
        return Path(render_clip(clip.id).path)

    def test_captions_go_above_a_face(
        self,
        client: TestClient,
        clip: Clip,
        recorded: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        seen: list[str] = []
        clear_style = safe_area.clear_style

        def remember(style: Any, words: list[Word], **options: Any) -> Any:
            seen.extend(word.text for word in words)
            return clear_style(style, words, **options)

        monkeypatch.setattr(safe_area, "clear_style", remember)
        result = self.export(client, clip, recorded, "never")
        # By everything that shows, as in the preview.
        assert seen[:2] == ["mijn", "stem."]
        # In the introduction, and in the video after it.
        for moment in (0.5, 5.3):
            [(top, bottom)] = text_at(result, moment)
            assert top >= 0.15, moment
            assert bottom <= FACE[0], moment

    def test_the_opening_text_takes_that_place(
        self, client: TestClient, clip: Clip, recorded: dict[str, Any]
    ) -> None:
        result = self.export(client, clip, recorded, "start")
        # Four seconds of the finished clip: two of them are the introduction.
        for moment in (0.5, 3.3):
            [title, caption] = text_at(result, moment)
            assert title[0] >= 0.15, moment
            assert title[1] < FACE[0] < caption[0], moment
            assert caption[1] <= 0.65, moment
        # The captions do not jump when the text goes.
        before, [after] = text_at(result, 3.3)[1], text_at(result, 5.3)
        assert after[1] == pytest.approx(before[1], abs=0.01)
