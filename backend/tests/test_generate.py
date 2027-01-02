"""Videos made from a text, by ComfyUI on another computer."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fake_comfyui import SECRET_IN_FILE, FakeComfyUI
from fastapi.testclient import TestClient
from generate_fixtures import (
    client,
    comfy,
    create,
    finish,
    save_address,
    state,
    until,
    until_status,
)
from media_files import run_ffmpeg

from trendknip import config, paths
from trendknip.addresses import AddressError
from trendknip.db import connection, rights_store, store
from trendknip.generate import address, project, service, workflow
from trendknip.generate.service import generator
from trendknip.jobs.exports import render_clip
from trendknip.jobs.traits import of_export
from trendknip.pipeline import ffmpeg
from trendknip.pipeline.branding import Branding
from trendknip.pipeline.transcript import Transcript

__all__ = ["client", "comfy"]


class TestAddress:
    @pytest.mark.parametrize(
        ("typed", "expected"),
        [
            ("", ""),
            ("192.168.1.20", "http://192.168.1.20:8188"),
            ("  gaming-pc ", "http://gaming-pc:8188"),
            ("192.168.1.20:9000", "http://192.168.1.20:9000"),
            ("http://192.168.1.20:80/", "http://192.168.1.20:80"),
            ("http://pc.local:8188/?workflow=a#b", "http://pc.local:8188"),
            ("https://pc.lan", "https://pc.lan:443"),
            ("[fd00::1]", "http://[fd00::1]:8188"),
        ],
    )
    def test_completes_what_the_user_typed(self, typed: str, expected: str) -> None:
        assert address.normalise(typed) == expected
        assert address.normalise(expected) == expected

    @pytest.mark.parametrize(
        ("typed", "code"),
        [
            ("https://comfy.example.com", "own_network_only"),
            ("8.8.8.8", "https_required"),
            ("http://me:secret@192.168.1.20", "bad_address"),
            ("ftp://192.168.1.20", "bad_address"),
            ("192.168.1", "bad_address"),
            ("192.168.1.20:port", "bad_address"),
        ],
    )
    def test_refuses_what_is_not_in_the_own_network(self, typed: str, code: str) -> None:
        with pytest.raises(AddressError) as caught:
            address.normalise(typed)
        assert caught.value.code == code

    def test_through_the_settings(self, client: TestClient) -> None:
        answer = client.put("/api/settings", json={"generate": {"comfyui_url": "10.0.0.5"}})
        assert answer.json()["generate"]["comfyui_url"] == "http://10.0.0.5:8188"
        assert save_address(client, "https://comfy.example.com") == 422
        assert config.load().generate.comfyui_url == "http://10.0.0.5:8188"


class TestWorkflow:
    def test_sizes_fit_the_model(self) -> None:
        for shapes in workflow.SIZES.values():
            for ratio, (width, height) in shapes.items():
                assert width % 32 == height % 32 == 0
                across, down = map(int, ratio.split(":"))
                assert width / height == pytest.approx(across / down, rel=0.04)
        assert [workflow.frames(s) % 4 for s in range(2, 6)] == [1, 1, 1, 1]
        assert workflow.frames(5) == 121  # as in the template

    def test_chooses_files_as_comfyui_calls_them(self) -> None:
        windows = "Wan\\wan2.2_ti2v_5B_fp16.safetensors"
        other = "a/Wan2.2_TI2V_5B_Q8.safetensors"
        assert workflow.choose("model", ["sdxl.safetensors", other, windows]) == windows
        assert workflow.choose("model", ["sdxl.safetensors", other]) == other
        # Made for another set of nodes.
        assert workflow.choose("text", ["umt5-xxl-enc-bf16.safetensors"]) is None
        assert workflow.choose("vae", ["wan_2.1_vae.safetensors"]) is None


class TestConnection:
    def test_ready(self, client: TestClient) -> None:
        answer = client.post("/api/generate/test").json()
        assert answer["ok"] and answer["code"] == "ok"
        assert answer["device"] == "AMD Radeon RX 6950 XT"

    def test_names_missing_files(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.files["VAELoader"] = ["wan_2.1_vae.safetensors"]
        answer = client.post("/api/generate/test").json()
        assert not answer["ok"] and answer["code"] == "comfyui_files_missing"
        assert answer["missing"] == ["wan2.2_vae.safetensors"]

    def test_too_old(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.nodes.remove("Wan22ImageToVideoLatent")
        assert client.post("/api/generate/test").json()["code"] == "comfyui_too_old"
        comfy.nodes.add("Wan22ImageToVideoLatent")
        comfy.has_jobs = False
        assert client.post("/api/generate/test").json()["code"] == "comfyui_too_old"

    def test_not_there(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.silent = True
        assert client.post("/api/generate/test").json()["code"] == "comfyui_odd"
        save_address(client, "http://127.0.0.1:9")
        assert client.post("/api/generate/test").json()["code"] == "comfyui_unreachable"
        save_address(client, "")
        assert client.post("/api/generate/test").json()["code"] == "comfyui_not_set"
        refused = client.post("/api/generate", json={"style_id": "modern", "prompt": "A fox"})
        assert refused.json()["detail"]["code"] == "comfyui_not_set"


class TestMaking:
    def test_from_text_to_an_exported_clip(self, client: TestClient, comfy: FakeComfyUI) -> None:
        video = create(client, prompt="A red fox in the snow.", quality="full")
        job = until(lambda: comfy.jobs and comfy.only_job())
        until(lambda: state(client, video)["stage"] == "waiting")
        comfy.jobs[job] = "in_progress"
        working = until(lambda: (s := state(client, video))["stage"] == "working" and s)
        assert working["started_at"] and working["status"] == "running"
        sent = comfy.work[job]
        # The style comes first, and then the description.
        text = sent["wanted"]["inputs"]["text"]
        assert text.startswith("photorealistic live-action") and text.endswith(
            ". A red fox in the snow."
        )
        assert sent["empty"]["inputs"]["width"] == 704
        comfy.jobs[job] = "completed"

        made = until_status(client, video, "done")
        assert made["stage"] is None and made["thumbnail_url"]
        until(lambda: "POST /free" in comfy.calls)

        project_job = client.get(f"/api/jobs/{made['job_id']}").json()
        assert project_job["status"] == "done" and project_job["provider"] == "generated"
        assert project_job["source"]["title"] == "A red fox in the snow."
        assert project_job["source"]["rights"]["basis"] == "made"
        (clip,) = client.get(f"/api/jobs/{made['job_id']}/clips").json()
        assert clip["duration_s"] == pytest.approx(49 / 24, abs=0.1)
        assert clip["framing"]["mode"] == "center" and clip["ratio"] == "9:16"
        assert clip["opening"]["warnings"] == []
        # Everything the editor asks for.
        for path in ("words", "crop-path"):
            assert client.get(f"/api/clips/{clip['id']}/{path}").status_code == 200
        for path in ("words", "pauses", "fillers", "voice"):
            found = client.get(f"/api/jobs/{made['job_id']}/{path}")
            assert found.status_code == 200, path
            assert found.json() == []
        edited = client.patch(
            f"/api/clips/{clip['id']}",
            json={"title_card": {"show": "always", "text": "Look"}, "pauses": "all"},
        )
        assert edited.status_code == 200

        exported = Path(render_clip(clip["id"]).path)
        info = ffmpeg.probe(exported)
        assert (info.width, info.height) == (1080, 1920)
        assert info.has_audio

    def test_the_description_does_not_stay_in_the_file(
        self, client: TestClient, comfy: FakeComfyUI
    ) -> None:
        finish(client, comfy)
        (source,) = store.list_sources()
        assert SECRET_IN_FILE.encode() not in Path(source.path).read_bytes()

    def test_judges_nothing(self, client: TestClient, comfy: FakeComfyUI) -> None:
        made = finish(client, comfy)
        (clip,) = store.list_clips(made["job_id"])
        edit = store.get_clip_edit(clip.id)
        assert edit
        traits = of_export(clip, edit, Branding())
        assert (traits.score, traits.opens_well, traits.opens_with_question) == (None, None, None)

    def test_keeps_sound_when_there_is_some(
        self, client: TestClient, comfy: FakeComfyUI, tmp_path: Path
    ) -> None:
        file = tmp_path / "sound.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "testsrc2=size=480x832:rate=24:duration=2"),
            *("-f", "lavfi", "-i", "sine=frequency=440:duration=2"),
            *("-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(file)),
        )
        comfy.file = file.read_bytes()
        finish(client, comfy)
        (source,) = store.list_sources()
        pcm = run_ffmpeg("-i", source.path, "-map", "0:a", "-f", "s16le", "-")
        assert any(pcm)

    def test_one_at_a_time(self, client: TestClient, comfy: FakeComfyUI) -> None:
        first, second = create(client), create(client, prompt="A second one")
        job = until(lambda: comfy.jobs and comfy.only_job())
        time.sleep(0.1)
        assert comfy.only_job() == job
        assert state(client, second)["status"] == "queued"
        comfy.jobs[job] = "completed"
        until_status(client, first, "done")
        until(lambda: len(comfy.jobs) == 2)
        # The model stays loaded while there is more to do.
        assert "POST /free" not in comfy.calls

    @pytest.mark.parametrize(
        "wrong",
        [
            {"style_id": None},
            {"prompt": "  "},
            {"prompt": "a" * 2001},
            {"seconds": 6},
            {"seconds": 1},
            {"ratio": "4:3"},
        ],
    )
    def test_refuses_odd_wishes(self, client: TestClient, wrong: dict[str, Any]) -> None:
        assert (
            client.post(
                "/api/generate", json={"style_id": "modern", "prompt": "A fox"} | wrong
            ).status_code
            == 422
        )

    def test_title(self) -> None:
        assert project.title_for("A fox") == "A fox"
        long = "A red fox walks slowly through deep snow, towards the camera, at sunrise"
        assert project.title_for(long) == "A red fox walks slowly through deep snow, towards the"
        assert len(project.title_for("x" * 200)) == 60


class TestTrouble:
    @pytest.mark.parametrize(
        ("kind", "message", "code"),
        [
            ("torch.OutOfMemoryError", "Allocation on device", "comfyui_memory"),
            ("RuntimeError", "HIP out of memory. Tried to allocate", "comfyui_memory"),
            ("ValueError", "something else", "comfyui_failed"),
        ],
    )
    def test_says_why_it_failed(
        self, client: TestClient, comfy: FakeComfyUI, kind: str, message: str, code: str
    ) -> None:
        video = create(client)
        job = until(lambda: comfy.jobs and comfy.only_job())
        comfy.fail(job, kind, message)
        assert until_status(client, video, "failed")["error_code"] == code
        # Trying again starts a new job.
        assert client.post(f"/api/generate/{video}/retry").status_code == 204
        until(lambda: len(comfy.jobs) == 2)

    def test_missing_files(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.files["UNETLoader"] = []
        video = create(client)
        assert until_status(client, video, "failed")["error_code"] == "comfyui_files_missing"
        assert not comfy.jobs

    def test_an_answer_that_got_lost(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.drop_next_answer = True
        video = create(client)
        until_status(client, video, "failed")
        job = comfy.only_job()
        comfy.jobs[job] = "completed"
        client.post(f"/api/generate/{video}/retry")
        until_status(client, video, "done")
        assert comfy.only_job() == job  # nothing was made twice

    def test_a_computer_that_is_silent_for_a_while(
        self, client: TestClient, comfy: FakeComfyUI
    ) -> None:
        video = create(client)
        job = until(lambda: comfy.jobs and comfy.only_job())
        until(lambda: state(client, video)["stage"] == "waiting")
        comfy.silent = True
        until(lambda: state(client, video)["stage"] == "silent")
        comfy.jobs[job] = "completed"
        comfy.silent = False
        until_status(client, video, "done")

    def test_a_computer_that_stays_silent(
        self, client: TestClient, comfy: FakeComfyUI, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(service, "PATIENCE_S", 0.1)
        video = create(client)
        job = until(lambda: comfy.jobs and comfy.only_job())
        until(lambda: state(client, video)["stage"] == "waiting")
        comfy.silent = True
        assert until_status(client, video, "failed")["error_code"] == "comfyui_odd"
        comfy.silent = False
        comfy.jobs[job] = "completed"
        client.post(f"/api/generate/{video}/retry")
        until_status(client, video, "done")
        assert comfy.only_job() == job

    def test_comfyui_was_started_again(self, client: TestClient, comfy: FakeComfyUI) -> None:
        video = create(client)
        until(lambda: state(client, video)["stage"] == "waiting")
        comfy.jobs.clear()
        assert until_status(client, video, "failed")["error_code"] == "comfyui_lost"

    def test_a_file_that_is_no_video(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.file = b"#EXTM3U\n/etc/passwd\n"
        video = create(client)
        until(lambda: comfy.jobs)
        comfy.jobs[comfy.only_job()] = "completed"
        assert until_status(client, video, "failed")["error_code"] == "comfyui_no_video"
        assert store.list_sources() == []
        assert list(paths.media_dir().iterdir()) == []


class TestStopping:
    def test_cancel(self, client: TestClient, comfy: FakeComfyUI) -> None:
        first, second = create(client), create(client)
        job = until(lambda: comfy.jobs and comfy.only_job())
        comfy.jobs["of somebody else"] = "in_progress"
        assert client.post(f"/api/generate/{second}/cancel").status_code == 204
        assert state(client, second)["status"] == "cancelled"
        assert client.post(f"/api/generate/{first}/cancel").status_code == 204
        until_status(client, first, "cancelled")
        assert comfy.jobs == {job: "cancelled", "of somebody else": "in_progress"}
        assert client.post(f"/api/generate/{first}/cancel").status_code == 409

    def test_cancel_while_the_other_computer_is_silent(
        self, client: TestClient, comfy: FakeComfyUI
    ) -> None:
        video = create(client)
        until(lambda: state(client, video)["stage"] == "waiting")
        comfy.silent = True
        client.post(f"/api/generate/{video}/cancel")
        until_status(client, video, "cancelled")

    def test_closing_the_app_goes_on_with_the_same_job(
        self, client: TestClient, comfy: FakeComfyUI
    ) -> None:
        video = create(client)
        until(lambda: state(client, video)["stage"] == "waiting")
        generator.stop()
        assert state(client, video)["status"] == "running"
        assert client.get("/api/health").json()["busy"] is False
        job = comfy.only_job()
        assert comfy.jobs[job] == "pending"  # the other computer was not stopped
        comfy.jobs[job] = "completed"
        # Another address in the settings: this one still is where it was sent.
        save_address(client, "http://127.0.0.1:9")
        generator.start()
        until_status(client, video, "done")
        assert comfy.only_job() == job

    def test_a_crash_while_the_project_was_made(
        self, client: TestClient, comfy: FakeComfyUI, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real = project._add_clip

        def crash(*_: Any) -> None:
            raise service._Stopping

        monkeypatch.setattr(project, "_add_clip", crash)
        video = create(client)
        job = until(lambda: comfy.jobs and comfy.only_job())
        comfy.jobs[job] = "completed"
        until(lambda: store.list_sources())
        monkeypatch.setattr(project, "_add_clip", real)
        until_status(client, video, "done")
        (source,) = store.list_sources()
        assert len(store.list_jobs_for_source(source.id)) == 1

    def test_removing(self, client: TestClient, comfy: FakeComfyUI) -> None:
        made = finish(client, comfy)
        assert client.delete(f"/api/generate/{made['id']}").status_code == 409
        # It goes away with its project, and the other way round nothing is left.
        (source,) = store.list_sources()
        assert client.delete(f"/api/sources/{source.id}").status_code == 204
        assert client.get("/api/generate").json() == []

        comfy.files["UNETLoader"] = []
        failed = create(client)
        until_status(client, failed, "failed")
        assert client.delete(f"/api/generate/{failed}").status_code == 204
        assert client.delete(f"/api/generate/{failed}").status_code == 404


def test_the_file_is_not_cleaned_up(client: TestClient, comfy: FakeComfyUI) -> None:
    """There is no original elsewhere."""
    made = finish(client, comfy)
    (clip,) = store.list_clips(made["job_id"])
    render_clip(clip.id)
    later = (datetime.now(UTC) + timedelta(days=99)).isoformat(timespec="seconds")
    assert rights_store.list_unused_since(later) == []
    with connection() as conn:
        conn.execute("UPDATE generations SET source_id = NULL")
    assert len(rights_store.list_unused_since(later)) == 1


def test_another_analysis_does_not_take_over_the_empty_transcript(
    client: TestClient, comfy: FakeComfyUI
) -> None:
    made = finish(client, comfy)
    (source,) = store.list_sources()
    job = client.post("/api/jobs", json={"source_id": source.id}).json()
    assert not (paths.job_work_dir(job["id"]) / "transcript.json").exists()
    assert Transcript.load(paths.job_work_dir(made["job_id"]) / "transcript.json").words == []


def test_nothing_private_in_the_log(
    client: TestClient, comfy: FakeComfyUI, caplog: pytest.LogCaptureFixture
) -> None:
    video = create(client, prompt="Grandma at home")
    job = until(lambda: comfy.jobs and comfy.only_job())
    comfy.fail(job, "ValueError", "Grandma at home")
    until_status(client, video, "failed")
    assert "Creating a video failed" in caplog.text
    assert "Grandma" not in caplog.text
    assert "Grandma" in json.dumps(client.get("/api/generate").json())
