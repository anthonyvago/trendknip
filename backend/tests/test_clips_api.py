"""Editing, previewing, and exporting clips through the API."""

from __future__ import annotations

import errno
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import frame_at, make_video, write_voice

from trendknip import app as app_module
from trendknip import config, own_clips, paths
from trendknip.db import store
from trendknip.db.models import Clip, ClipEdit, Export, Framing, Job, new_id
from trendknip.errors import Space
from trendknip.jobs.exports import MediaMissing, fingerprint, is_current, render_clip
from trendknip.pipeline import encoders, ffmpeg
from trendknip.pipeline.captions import get_style
from trendknip.pipeline.export import ExportError
from trendknip.pipeline.reframe import FaceDetectionUnavailable
from trendknip.pipeline.runner import JobWorkspace
from trendknip.pipeline.transcript import Transcript, Word

#: Word i is spoken from i to i + 0.8 seconds.
TEXTS = ["Dit", "is", "een", "heel", "korte", "test"]
TEXTS += ["van", "het", "knippen", "met", "twaalf", "woorden."]


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    def no_faces(*_: object, **__: object):
        raise FaceDetectionUnavailable("not in this test")

    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    monkeypatch.setattr("trendknip.pipeline.reframe.look", no_faces)
    monkeypatch.setattr(encoders, "hardware_encoder", lambda: None)
    fast = encoders.Encoder("libx264", ("-preset", "ultrafast", "-crf", "{q}"))
    monkeypatch.setattr(encoders, "SOFTWARE", fast)
    with make_client() as test_client:
        yield test_client


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("media")
    return make_video(folder / "Podcast.mp4", size="640x360", duration_s=12)


@pytest.fixture
def clip(client: TestClient, video: Path) -> str:
    """A finished job with one clip of words 2 up to and including 6."""
    response = client.post("/api/sources/import", json={"path": str(video)})
    settings = {"export": {"caption_style": "karaoke_fill", "ratio": "1:1"}}
    job = store.create_job(
        Job(id=new_id(), source_id=response.json()["id"], status="done", settings=settings)
    )
    transcript = Transcript(words=[Word(t, float(i), i + 0.8) for i, t in enumerate(TEXTS)])
    transcript.save(paths.job_work_dir(job.id) / "transcript.json")
    clip = Clip(
        id=new_id(),
        job_id=job.id,
        rank=1,
        start_s=1.85,
        end_s=6.95,
        start_word=2,
        end_word=6,
        title="Een clip",
        provider="quick",
    )
    store.replace_clips(job.id, [clip])
    return clip.id


def patch(client: TestClient, clip_id: str, **changes: Any) -> dict[str, Any]:
    response = client.patch(f"/api/clips/{clip_id}", json=changes)
    assert response.status_code == 200, response.text
    return response.json()


def refused(client: TestClient, clip_id: str, **changes: Any) -> str:
    response = client.patch(f"/api/clips/{clip_id}", json=changes)
    assert response.status_code == 422
    return response.json()["detail"]["code"]


class TestReading:
    def test_starts_with_the_settings_of_the_analysis(self, client: TestClient, clip: str) -> None:
        body = client.get(f"/api/clips/{clip}").json()

        assert body["duration_s"] == pytest.approx(5.1)
        assert (body["caption_style"], body["ratio"]) == ("karaoke_fill", "1:1")
        assert body["caption_position"] is None
        assert body["framing"] == {"mode": "auto", "x": 0.5, "y": 0.5}
        assert (body["word_edits"], body["exports"]) == ({}, [])
        assert body["provider"] == "quick"
        assert client.get(f"/api/jobs/{body['job_id']}/clips").json() == [body]

    def test_caption_styles(self, client: TestClient) -> None:
        styles = client.get("/api/caption-styles").json()

        assert [s["id"] for s in styles] == ["bold_pop", "karaoke_fill", "clean_lower", "boxed"]
        assert styles[0]["css_font_scale"] == pytest.approx(0.5769, abs=0.001)

    def test_unknown_clips(self, client: TestClient) -> None:
        for method, path in (
            ("GET", ""),
            ("PATCH", ""),
            ("GET", "/words"),
            ("GET", "/crop-path"),
            ("POST", "/export"),
        ):
            response = client.request(method, f"/api/clips/nope{path}", json={})
            assert response.status_code == 404
            assert response.json()["detail"]["code"] == "not_found"

    def test_words_with_context(self, client: TestClient, clip: str) -> None:
        inside = client.get(f"/api/clips/{clip}/words").json()
        around = client.get(f"/api/clips/{clip}/words?context_s=2").json()

        assert [w["index"] for w in inside] == [2, 3, 4, 5, 6]
        assert [w["index"] for w in around] == [0, 1, 2, 3, 4, 5, 6, 7, 8]
        assert inside[0] == {
            "index": 2,
            "text": "een",
            "original": "een",
            "start": 2.0,
            "end": 2.8,
        }


class TestTrimming:
    def test_by_words(self, client: TestClient, clip: str) -> None:
        body = patch(client, clip, start_word=1, end_word=4)

        assert (body["start_word"], body["end_word"]) == (1, 4)
        # A little room, but never into the words next to it.
        assert body["start_s"] == pytest.approx(0.88)
        assert body["end_s"] == pytest.approx(4.92)

    def test_an_edge_that_stays_is_left_alone(self, client: TestClient, clip: str) -> None:
        body = patch(client, clip, start_word=2, end_word=4)

        assert body["start_s"] == 1.85

    def test_undoing_a_trim_restores_the_original_cut(self, client: TestClient, clip: str) -> None:
        before = client.get(f"/api/clips/{clip}").json()

        patch(client, clip, start_word=0, end_word=9)
        patch(client, clip, start_word=3)
        patch(client, clip, end_word=4)

        assert patch(client, clip, start_word=2, end_word=6) == before

    def test_times_snap_to_words(self, client: TestClient, clip: str) -> None:
        body = patch(client, clip, start_s=3.2, end_s=5.6)

        assert (body["start_word"], body["end_word"]) == (3, 5)
        assert body["start_s"] == pytest.approx(2.88)
        assert patch(client, clip, start_s=body["start_s"], end_s=body["end_s"]) == body

    def test_never_past_the_end_of_the_video(self, client: TestClient, clip: str) -> None:
        body = patch(client, clip, end_s=500)

        assert body["end_word"] == len(TEXTS) - 1
        assert body["end_s"] <= 12

    @pytest.mark.parametrize(
        "change",
        [
            {"start_word": 6, "end_word": 5},
            {"end_word": 12},
            {"start_word": 7},
            {"start_s": 5, "end_s": 4},
        ],
    )
    def test_impossible_ranges(self, client: TestClient, clip: str, change) -> None:
        before = client.get(f"/api/clips/{clip}").json()

        assert refused(client, clip, **change) == "bad_range"
        assert client.get(f"/api/clips/{clip}").json() == before


class TestEditing:
    def test_corrections_survive_trimming(self, client: TestClient, clip: str) -> None:
        body = patch(client, clip, word_edits={"3": " hele ", "5": "", "4": "korte"})
        # Unchanged text is not a correction.
        assert body["word_edits"] == {"3": "hele", "5": ""}

        patch(client, clip, start_word=4)
        assert patch(client, clip, start_word=2)["word_edits"] == {"3": "hele", "5": ""}
        words = client.get(f"/api/clips/{clip}/words").json()
        assert [(w["text"], w["original"]) for w in words[1:4]] == [
            ("hele", "heel"),
            ("korte", "korte"),
            ("", "test"),
        ]

        assert patch(client, clip, word_edits={})["word_edits"] == {}

    def test_look(self, client: TestClient, clip: str) -> None:
        framing = {"mode": "manual", "x": 0.2, "y": 0.9}

        patch(client, clip, caption_style="boxed", caption_position=0.5, ratio="9:16")
        body = patch(client, clip, framing=framing, title="  Nieuwe\ntitel ", status="kept")

        assert (body["caption_style"], body["caption_position"]) == ("boxed", 0.5)
        assert (body["ratio"], body["framing"]) == ("9:16", framing)
        assert (body["title"], body["status"]) == ("Nieuwe titel", "kept")
        # Null goes back to the position of the style.
        assert patch(client, clip, caption_position=None)["caption_position"] is None

    def test_nothing_is_saved_when_one_part_is_wrong(self, client: TestClient, clip: str) -> None:
        before = client.get(f"/api/clips/{clip}").json()

        assert refused(client, clip, title="x", caption_style="nope") == "unknown_style"
        assert refused(client, clip, title="x", word_edits={"99": "x"}) == "bad_range"
        for change in (
            {"ratio": "4:3"},
            {"framing": {"mode": "manual", "x": 2, "y": 0}},
            {"caption_position": 1.5},
            {"status": "gone"},
            {"status": "exported"},
            {"unknown": 1},
        ):
            assert refused(client, clip, title="x", **change) == "invalid_request"

        assert client.get(f"/api/clips/{clip}").json() == before


class TestPauses:
    """Between words 3 and 4 the sound is silent for a while, and between 5 and 6."""

    @pytest.fixture(autouse=True)
    def silences(self, client: TestClient, clip: str) -> None:
        job_id = client.get(f"/api/clips/{clip}").json()["job_id"]
        spoken = [(2.0, 2.4), (3.0, 3.1), (4.3, 4.6), (5.0, 5.2), (5.8, 6.6), (8.5, 8.9)]
        texts = zip(TEXTS[2:], spoken, strict=False)
        words = [Word("Dit", 0, 0.5), Word("is", 1, 1.4), *(Word(t, *at) for t, at in texts)]
        folder = paths.job_work_dir(job_id)
        Transcript(words=words).save(folder / "transcript.json")
        # There is a sound in the other gaps, such as a laugh.
        write_voice(folder / "audio.wav", [(0, 3.1), (4.3, 5.2), (5.8, 6.6), (8.5, 8.9)])

    def test_the_list_covers_the_whole_video(self, client: TestClient, clip: str) -> None:
        job_id = client.get(f"/api/clips/{clip}").json()["job_id"]

        assert client.get(f"/api/jobs/{job_id}/pauses").json() == [
            {"word": 4, "start_s": 3.28, "end_s": 4.18, "long": True},
            {"word": 6, "start_s": 5.38, "end_s": 5.68, "long": False},
            {"word": 7, "start_s": 6.78, "end_s": 8.38, "long": True},
        ]
        assert client.get("/api/jobs/nope/pauses").json()["detail"]["code"] == "not_found"

    def test_the_clip_gets_shorter(self, client: TestClient, clip: str) -> None:
        before = client.get(f"/api/clips/{clip}").json()
        assert (before["pauses"], before["kept_pauses"]) == ("keep", [])

        assert patch(client, clip, pauses="long")["duration_s"] == pytest.approx(5.1 - 0.9)
        body = patch(client, clip, pauses="all")
        assert body["duration_s"] == pytest.approx(5.1 - 1.2)
        # The range stays that of the source.
        assert (body["start_s"], body["end_s"]) == (1.85, 6.95)

        body = patch(client, clip, kept_pauses=[6, 4, 6])
        assert (body["kept_pauses"], body["duration_s"]) == ([4, 6], pytest.approx(5.1))
        assert patch(client, clip, kept_pauses=[], pauses="keep") == before

    def test_follows_a_trim(self, client: TestClient, clip: str) -> None:
        patch(client, clip, pauses="all")

        body = patch(client, clip, start_word=4)

        assert body["duration_s"] == pytest.approx(body["end_s"] - body["start_s"] - 0.3)

    def test_what_makes_no_sense(self, client: TestClient, clip: str) -> None:
        assert refused(client, clip, pauses="some") == "invalid_request"
        assert refused(client, clip, kept_pauses=[0]) == "bad_range"
        assert refused(client, clip, kept_pauses=[8]) == "bad_range"

    @pytest.mark.slow
    def test_export(self, client: TestClient, clip: str) -> None:
        patch(client, clip, pauses="all", framing={"mode": "center"})

        export = render_clip(clip)

        assert ffmpeg.probe(Path(export.path)).duration_s == pytest.approx(3.9, abs=0.05)
        assert client.get(f"/api/clips/{clip}").json()["exports"][0]["is_current"]
        for change in ({"pauses": "long"}, {"pauses": "all", "kept_pauses": [4]}):
            body = patch(client, clip, **change)
            assert not body["exports"][0]["is_current"]
        assert patch(client, clip, kept_pauses=[])["exports"][0]["is_current"]

    @pytest.mark.slow
    def test_a_choice_that_cuts_nothing_changes_no_export(
        self, client: TestClient, clip: str
    ) -> None:
        # Between words 0 and 3 nothing is silent for a second, and no more in this clip.
        patch(client, clip, end_word=3, framing={"mode": "center"})
        render_clip(clip)

        for change in ({"pauses": "long"}, {"pauses": "all"}, {"kept_pauses": [4]}):
            assert patch(client, clip, **change)["exports"][0]["is_current"]


class TestCropPath:
    def test_follows_the_saved_choices(self, client: TestClient, clip: str) -> None:
        def segment() -> dict[str, Any]:
            path = client.get(f"/api/clips/{clip}/crop-path").json()
            assert (path["source_width"], path["source_height"]) == (640, 360)
            return path["segments"][0]

        assert segment()["width"] == 360
        assert segment()["end_s"] == pytest.approx(5.1)

        patch(client, clip, ratio="9:16", framing={"mode": "manual", "x": 0, "y": 0}, end_word=3)
        manual = segment()
        assert (manual["width"], manual["keyframes"][0]["x"]) == (202, 0)
        assert manual["end_s"] == pytest.approx(3.92 - 1.85)

        patch(client, clip, framing={"mode": "fit"})
        assert segment()["fit"] is True


class TestIsCurrent:
    CLIP = Clip("c", "j", 1, 5, start_word=1, end_word=4, clear_captions=False)
    EDIT = ClipEdit(clip_id="c", word_edits={2: "x", 9: "outside"})

    def exported(self) -> Export:
        mark = fingerprint(self.CLIP, self.EDIT, get_style(self.EDIT.caption_style), -14)
        return Export(id="e", clip_id="c", path="/x.mp4", fingerprint=mark)

    @pytest.mark.parametrize(
        "change",
        [
            {"word_edits": {}},
            {"word_edits": {2: "y"}},
            {"caption_style": "boxed"},
            {"caption_position": 0.3},
            {"ratio": "1:1"},
            {"framing": Framing("fit")},
            {"framing": Framing("manual", 0.1)},
        ],
    )
    def test_notices_edits(self, change: dict[str, Any]) -> None:
        assert not is_current(self.exported(), self.CLIP, replace(self.EDIT, **change))

    def test_notices_a_trim(self) -> None:
        assert not is_current(self.exported(), replace(self.CLIP, end_s=4), self.EDIT)

    def test_notices_another_loudness(self) -> None:
        exported = self.exported()
        config.save(config.Settings(export=config.ExportSettings(loudness_lufs=-20)))

        assert not is_current(exported, self.CLIP, self.EDIT)

    def test_an_export_from_before_pauses_stays_current(self) -> None:
        # Made by the version without this choice.
        old = "a36ede28f3b66b471bf408969a39619d1ec00f3428026755a9787da0a9acba20"
        assert fingerprint(self.CLIP, self.EDIT, get_style("bold_pop"), -14) == old

    def test_ignores_what_is_not_in_the_video(self) -> None:
        clip = replace(self.CLIP, title="new", status="exported")
        edit = replace(self.EDIT, word_edits={2: "x"}, updated_at="later")

        assert is_current(self.exported(), clip, edit)


@pytest.mark.slow
def test_an_empty_title_changes_nothing(client: TestClient, clip: str) -> None:
    patch(client, clip, title="Een titel")
    assert patch(client, clip, title="  ", status="kept")["title"] == "Een titel"


class TestExport:
    def finish(self, client: TestClient, task: dict[str, Any], *wanted: str) -> dict[str, Any]:
        for _ in range(600):
            tasks = {t["id"]: t for t in client.get("/api/exports/tasks").json()}
            if tasks[task["id"]]["status"] in (wanted or ("done", "failed", "cancelled")):
                return tasks[task["id"]]
            time.sleep(0.1)
        raise AssertionError("the export did not finish")

    def start(self, client: TestClient, clip: str) -> dict[str, Any]:
        response = client.post(f"/api/clips/{clip}/export")
        assert response.status_code == 202, response.text
        return response.json()

    def test_trim_correct_reframe_and_export(self, client: TestClient, clip: str) -> None:
        patch(
            client,
            clip,
            start_word=3,
            end_word=5,
            word_edits={"4": "lange"},
            ratio="9:16",
            framing={"mode": "fit"},
            caption_style="bold_pop",
            title="Wat: een clip?",
        )
        client.put("/api/settings", json={"export": {"write_srt": True}})

        task = self.finish(client, self.start(client, clip))

        assert (task["status"], task["progress"], task["error_code"]) == ("done", 1, None)
        export = task["export"]
        assert export["filename"] == "Wat een clip_9x16.mp4"
        assert (export["ratio"], export["style"], export["exists"]) == ("9:16", "bold_pop", True)
        file = Path(export["path"])
        info = ffmpeg.probe(file)
        assert (info.width, info.height) == (1080, 1920)
        assert info.duration_s == pytest.approx(5.92 - 2.88, abs=0.05)
        assert "heel lange test" in file.with_suffix(".srt").read_text(encoding="utf-8")
        assert (frame_at(file, 0.5)[1090:1240].min(axis=2) > 240).any(), "no captions"

        body = client.get(f"/api/clips/{clip}").json()
        assert body["status"] == "exported"
        assert body["exports"] == [export]

        # A second export never replaces the first.
        again = self.finish(client, self.start(client, clip))
        assert again["export"]["filename"] == "Wat een clip_9x16 (2).mp4"
        file.unlink()
        exports = client.get(f"/api/clips/{clip}").json()["exports"]
        assert sorted(e["exists"] for e in exports) == [False, True]

    def test_says_whether_an_export_is_current(self, client: TestClient, clip: str) -> None:
        def current() -> tuple[bool, bool]:
            [task] = client.get("/api/exports/tasks").json()
            [export] = client.get(f"/api/clips/{clip}").json()["exports"]
            return export["is_current"], task["export"]["is_current"]

        patch(client, clip, start_word=3, end_word=5, framing={"mode": "center"})
        task = self.finish(client, self.start(client, clip))
        assert task["export"]["is_current"] is True
        assert current() == (True, True)

        patch(client, clip, title="Another title")
        assert current() == (True, True)
        patch(client, clip, caption_position=0.5)
        assert current() == (False, False)
        # Undoing the change makes the file good again.
        patch(client, clip, caption_position=None)
        assert current() == (True, True)

    def test_a_style_of_the_user(self, client: TestClient, clip: str) -> None:
        style = get_style("boxed").model_dump() | {
            **{"id": "user-0a1b2c3d", "name": "Mijn stijl", "font": "Archivo", "bold": True},
            **{"size": 0.06, "position": 0.4, "box": {"color": "#7A3B10", "opacity": 1}},
            **{"primary": "#40FFE0", "animation": "none", "accent": None},
        }
        url = "/api/caption-styles/user-0a1b2c3d"
        assert client.put(url, json=style).status_code == 200
        assert client.get("/api/caption-styles").json()[-1] == {
            **style,
            **{"builtin": False, "css_font_scale": pytest.approx(0.662252)},
        }

        patch(client, clip, caption_style=style["id"], ratio="9:16")
        export = self.finish(client, self.start(client, clip))["export"]
        frame = frame_at(Path(export["path"]), 0.5)

        def rows_with(colour: tuple[int, int, int]) -> np.ndarray:
            near = (abs(frame - np.array(colour)) < 30).all(axis=2)
            return np.flatnonzero(near.sum(axis=1) > 5)

        box, text = rows_with((0x7A, 0x3B, 0x10)), rows_with((0x40, 0xFF, 0xE0))
        # One line of text, with the padding of docs/API.md around it.
        assert box.max() == pytest.approx(1920 * (0.6 + 0.12 * 0.06), abs=6)
        assert box.max() - box.min() == pytest.approx(1920 * 0.06 * 1.24, abs=8)
        assert box.min() < text.min() < text.max() < box.max()

        # Without the style, the clip can still be exported, in the default one.
        assert client.delete(url).status_code == 204
        task = self.finish(client, self.start(client, clip))
        assert task["status"] == "done"
        frame = frame_at(Path(task["export"]["path"]), 0.5)
        assert rows_with((0x7A, 0x3B, 0x10)).size < 10

    def test_cancel(self, client: TestClient, clip: str, monkeypatch: pytest.MonkeyPatch) -> None:
        # Takes minutes, so it is certainly still running when it is cancelled.
        slow = encoders.Encoder("libx264", ("-preset", "placebo", "-crf", "{q}"))
        monkeypatch.setattr(encoders, "SOFTWARE", slow)
        # The graphics chip of a Mac would be done at once.
        monkeypatch.setattr(encoders, "hardware_encoder", lambda: None)
        processes = []
        popen = ffmpeg.subprocess.Popen

        def remember(*args: Any, **kwargs: Any):
            processes.append(popen(*args, **kwargs))
            return processes[-1]

        monkeypatch.setattr(ffmpeg.subprocess, "Popen", remember)

        running = self.start(client, clip)
        assert self.start(client, clip)["id"] == running["id"]
        patch(client, clip, ratio="16:9")
        waiting = self.start(client, clip)
        assert waiting["id"] != running["id"]
        self.finish(client, running, "running")
        while not any("graph.txt" in " ".join(p.args) for p in list(processes)):
            time.sleep(0.05)
        source_id = store.get_job(store.get_clip(clip).job_id).source_id
        assert client.delete(f"/api/sources/{source_id}").json()["detail"]["code"] == "busy"

        assert client.post(f"/api/exports/tasks/{waiting['id']}/cancel").status_code == 200
        client.post(f"/api/exports/tasks/{running['id']}/cancel")

        for task in (running, waiting):
            ended = self.finish(client, task)
            assert (ended["status"], ended["export"]) == ("cancelled", None)
        assert all(p.poll() is not None for p in processes)
        assert list(paths.exports_dir().iterdir()) == []
        assert list((paths.work_dir() / "exports").iterdir()) == []
        assert client.get(f"/api/clips/{clip}").json()["status"] == "candidate"
        assert client.delete(f"/api/sources/{source_id}").status_code == 204

    @pytest.mark.parametrize(
        ("meanwhile", "status"),
        [
            ({"status": "discarded"}, "discarded"),
            ({"end_word": 4}, "kept"),
            ({"word_edits": {"3": "anders"}}, "kept"),
            ({"title": "Nieuwe titel"}, "exported"),
        ],
    )
    def test_what_the_user_does_during_an_export_stands(
        self,
        client: TestClient,
        clip: str,
        monkeypatch: pytest.MonkeyPatch,
        meanwhile: dict[str, Any],
        status: str,
    ) -> None:
        patch(client, clip, end_word=3, status="kept")
        rendering, finish = threading.Event(), threading.Event()

        def slow(request: Any, **_: Any) -> Path:
            rendering.set()
            assert finish.wait(10)
            file = request.directory / "clip.mp4"
            file.touch()
            return file

        monkeypatch.setattr("trendknip.jobs.exports.export.export_clip", slow)
        task = self.start(client, clip)
        assert rendering.wait(10)
        patch(client, clip, **meanwhile)
        finish.set()

        assert self.finish(client, task)["status"] == "done"
        assert client.get(f"/api/clips/{clip}").json()["status"] == status

    def test_for_the_publish_part(
        self, client: TestClient, clip: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        patch(client, clip, end_word=3)

        export = render_clip(clip)

        assert store.list_exports(clip) == [export]
        # What it was like, for the results of the user.
        assert export.traits is not None
        assert (export.traits.duration_s, export.traits.text_on_screen) == (
            pytest.approx(store.get_clip(clip).duration_s, abs=0.05),
            False,
        )
        assert Path(export.path).is_file()

        def fail(*_: object, **__: object):
            raise ExportError("disk_full", "full", Space(900, 100))

        monkeypatch.setattr("trendknip.jobs.exports.export.export_clip", fail)
        with pytest.raises(ExportError) as error:
            render_clip(clip)
        assert error.value.code == "disk_full"
        task = client.get("/api/exports/tasks").json()[-1]
        assert (task["needed_bytes"], task["free_bytes"]) == (900, 100)
        with pytest.raises(MediaMissing):
            render_clip("nope")

    def test_a_failure_is_logged_without_the_name_of_the_clip(
        self,
        client: TestClient,
        clip: str,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        patch(client, clip, end_word=3, title="Geheime clip")

        def fail(_: Path, destination: Path) -> None:
            assert "geheime" in destination.name.lower()
            raise PermissionError(errno.EACCES, "Permission denied", str(destination))

        monkeypatch.setattr("trendknip.pipeline.export._move", fail)

        task = self.finish(client, self.start(client, clip))

        assert (task["status"], task["error_code"]) == ("failed", "folder_unavailable")
        assert "PermissionError: errno 13" in caplog.text
        assert "geheime" not in caplog.text.lower()

    def test_the_chosen_folder(self, client: TestClient, clip: str, tmp_path: Path) -> None:
        settings = {"directory": str(tmp_path / "clips"), "filename_pattern": "{rank} {project}"}
        client.put("/api/settings", json={"export": settings})
        patch(client, clip, end_word=3)

        task = self.finish(client, self.start(client, clip))
        assert Path(task["export"]["path"]) == tmp_path / "clips" / "1 Podcast.mp4"

        settings = {"directory": str(tmp_path / "gone" / "clips")}
        client.put("/api/settings", json={"export": settings})
        task = self.finish(client, self.start(client, clip))
        assert (task["status"], task["error_code"]) == ("failed", "folder_unavailable")

    def test_without_the_video(self, client: TestClient, clip: str) -> None:
        source = store.list_sources()[0]
        Path(source.path).unlink()

        response = client.post(f"/api/clips/{clip}/export")

        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "media_missing"
        assert client.post("/api/exports/tasks/nope/cancel").status_code == 404

    def test_closing_the_app_stops_an_export(
        self,
        client: TestClient,
        clip: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        slow = encoders.Encoder("libx264", ("-preset", "placebo", "-crf", "{q}"))
        monkeypatch.setattr(encoders, "SOFTWARE", slow)
        self.finish(client, self.start(client, clip), "running")

        started = time.monotonic()
        client.__exit__(None, None, None)

        assert time.monotonic() - started < 5
        assert list(paths.exports_dir().iterdir()) == []
        client.__enter__()


class TestOwnClip:
    """A part that the user marks in the transcript."""

    @pytest.fixture
    def job(self, clip: str) -> str:
        found = store.get_clip(clip)
        assert found
        return found.job_id

    def create(self, client: TestClient, job: str, first: int, last: int):
        body = {"start_word": first, "end_word": last}
        return client.post(f"/api/jobs/{job}/clips", json=body)

    def test_shows_the_whole_transcript(self, client: TestClient, job: str) -> None:
        words = client.get(f"/api/jobs/{job}/words").json()
        assert [word["text"] for word in words] == TEXTS
        assert client.get("/api/jobs/nope/words").status_code == 404

    def test_makes_a_clip_after_the_others(self, client: TestClient, job: str) -> None:
        response = self.create(client, job, 1, 4)
        assert response.status_code == 201
        own = response.json()
        assert (own["start_word"], own["end_word"], own["rank"]) == (1, 4, 2)
        assert (own["provider"], own["status"]) == ("own", "candidate")
        assert own["clear_captions"] is True
        assert own["title"] == "is een heel korte"
        # The settings of the analysis count here too.
        assert own["ratio"] == "1:1"
        clips = client.get(f"/api/jobs/{job}/clips").json()
        assert [other["id"] for other in clips][-1] == own["id"]
        # It can be edited like any other.
        patched = client.patch(f"/api/clips/{own['id']}", json={"start_word": 2})
        assert patched.json()["start_word"] == 2

    def test_refuses_an_impossible_part(self, client: TestClient, job: str) -> None:
        for first, last in ((4, 1), (0, 12), (99, 100)):
            response = self.create(client, job, first, last)
            assert response.json()["detail"]["code"] == "bad_range"

    def test_helps_when_the_search_found_nothing(self, client: TestClient, job: str) -> None:
        store.replace_clips(job, [])
        store.update_job(job, status="failed", error_code="no_clips")
        assert self.create(client, job, 0, 11).status_code == 201
        after = client.get(f"/api/jobs/{job}").json()
        assert (after["status"], after["error_code"], after["clip_count"]) == ("done", None, 1)

    def test_not_while_the_search_is_going_on(self, client: TestClient, job: str) -> None:
        store.update_job(job, status="running")
        assert self.create(client, job, 0, 3).json()["detail"]["code"] == "job_not_done"

    def test_a_long_first_sentence_becomes_a_title_of_whole_words(self) -> None:
        text = "Dit is een zin die echt veel te lang is om helemaal in een titel te passen."
        words = [Word(word, i, i + 0.8) for i, word in enumerate(text.split())]
        title = own_clips._title(Transcript(words=words), 0, len(words) - 1)
        assert title == "Dit is een zin die echt veel te lang is om helemaal in een"


def test_choosing_automatic_again_makes_a_new_frame(client: TestClient, clip: str) -> None:
    def choose(mode: str) -> None:
        response = client.patch(f"/api/clips/{clip}", json={"framing": {"mode": mode}})
        assert response.status_code == 200

    crops = JobWorkspace(client.get(f"/api/clips/{clip}").json()["job_id"]).root / "crops"
    crops.mkdir(parents=True, exist_ok=True)
    old = crops / f"{clip}-old.json"
    old.write_text("{}")
    choose("auto")
    assert old.exists(), "it was automatic already"
    choose("center")
    assert old.exists()
    choose("auto")
    assert not old.exists()
