"""Jobs through the API, with the worker running and the slow parts replaced."""

from __future__ import annotations

import asyncio
import errno
import json
import logging
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from spoken import strong_words

from trendknip import addresses, config, models, paths, rights
from trendknip import app as app_module
from trendknip.api import jobs as jobs_api
from trendknip.config import Settings
from trendknip.db import store
from trendknip.db.models import Clip, Job, Source, new_id
from trendknip.errors import JobCancelled, JobError
from trendknip.jobs import events
from trendknip.jobs import queue as queue_module
from trendknip.jobs.events import Event, EventBroker
from trendknip.pipeline import ffmpeg, framing, prepare, transcribe
from trendknip.pipeline.transcript import Transcript
from trendknip.providers import ClipCandidate
from trendknip.providers.anthropic_provider import AnthropicProvider
from trendknip.providers.ollama_provider import OllamaProvider

SECRET_WORDS = "geheime woorden"


def spoken() -> Transcript:
    return Transcript(words=strong_words(120), language="nl", model="small")


@pytest.fixture
def pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every stage succeeds at once. Tests replace the part they are about."""

    def extract_audio(source: Path, destination: Path, **_: Any) -> Path:
        destination.write_bytes(b"audio")
        return destination

    monkeypatch.setattr(prepare, "extract_audio", extract_audio)
    monkeypatch.setattr(prepare, "detect_silences", lambda *_, **__: [])
    monkeypatch.setattr(transcribe, "transcribe", lambda *_, **__: spoken())
    monkeypatch.setattr(framing, "crop_path_for", lambda *_, **__: None)
    monkeypatch.setattr(models, "ensure", lambda model_id, **_: Path(model_id))


@pytest.fixture
def client(trendknip_home: Path, pipeline: None) -> Iterator[TestClient]:
    with make_client() as test_client:
        yield test_client


@pytest.fixture
def idle_client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Without the worker, so jobs stay queued."""
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def add_source(tmp_path: Path, **changes: Any) -> Source:
    media = tmp_path / "video.mp4"
    media.write_bytes(b"video")
    details = {"path": str(media), "title": "Titel", "duration_s": 60.0} | changes
    source = store.create_source(Source(id=new_id(), type="upload", **details))
    rights.choose(source, "own")
    return source


def start(client: TestClient, source: Source) -> str:
    response = client.post("/api/jobs", json={"source_id": source.id})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def wait_for(client: TestClient, job_id: str, *statuses: str) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.02)
    raise AssertionError(job)


def waits_for_speech(client: TestClient, job_id: str) -> None:
    """A job that has done what it could, and waits for another one."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if (job["status"], job["current_stage"]) == ("queued", "transcribe"):
            return
        time.sleep(0.02)
    raise AssertionError(job)


def finish(client: TestClient, source: Source) -> dict[str, Any]:
    return wait_for(client, start(client, source), "done", "failed", "cancelled")


def use_anthropic(client: TestClient, *, model: str, key: str | None, accepted: bool) -> None:
    if key:
        client.put("/api/settings/secrets/anthropic", json={"value": key})
    client.put(
        "/api/settings",
        json={
            "active_provider": "anthropic",
            "providers": {"anthropic": {"model": model}},
            "general": {"ai_notice_accepted": ["anthropic"] if accepted else []},
        },
    )


def raising(error: BaseException) -> Callable[..., Any]:
    def fail(*_: Any, **__: Any) -> Any:
        raise error

    return fail


def read_events(client: TestClient, job_id: str) -> list[tuple[str, dict[str, Any]]]:
    text = client.get(f"/api/jobs/{job_id}/events").text.replace("\r\n", "\n")
    found = []
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        found.append((fields["event"], json.loads(fields["data"])))
    return found


class TestLifecycle:
    def test_a_job_ends_with_ranked_clips_and_no_exports(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        job = finish(client, add_source(tmp_path))
        assert job["status"] == "done", job
        assert job["current_stage"] == "captions"
        assert job["progress"] == 1
        assert job["error_code"] is None
        assert job["finished_at"]
        clips = client.get(f"/api/jobs/{job['id']}/clips").json()
        assert len(clips) == job["clip_count"] > 0
        assert [clip["rank"] for clip in clips] == list(range(1, len(clips) + 1))
        assert all(clip["exports"] == [] for clip in clips)
        assert store.list_clips(job["id"])[0].provider == "quick"

    def test_the_job_keeps_the_settings_it_started_with(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        client.put("/api/settings", json={"clips": {"max_clips": 1}})
        job = finish(client, add_source(tmp_path))
        assert job["clip_count"] == 1
        stored = store.get_job(job["id"])
        assert stored is not None
        client.put("/api/settings", json={"clips": {"max_clips": 9}})
        assert Settings.model_validate(stored.settings).clips.max_clips == 1

    def test_subtitles_replace_transcription(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(transcribe, "transcribe", raising(AssertionError("not needed")))
        lines = [
            f"{i}\n00:00:{i * 5:02},000 --> 00:00:{i * 5 + 4:02},000\nDit is regel {i}.\n"
            for i in range(11)
        ]
        subtitles = tmp_path / "s.srt"
        subtitles.write_text("\n".join(lines))
        job = finish(client, add_source(tmp_path, subtitles_path=str(subtitles)))
        assert job["status"] == "done", job
        row = store.get_transcript(job["id"])
        assert row is not None and row.source == "subtitles"

    def test_a_deleted_caption_style_falls_back(self, client: TestClient, tmp_path: Path) -> None:
        client.put("/api/settings", json={"export": {"caption_style": "gone"}})
        job = store.get_job(finish(client, add_source(tmp_path))["id"])
        assert job is not None and job.status == "done"
        assert job.settings["export"]["caption_style"] == "bold_pop"

    def test_without_the_face_model_there_are_still_clips(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(models, "ensure", raising(models.ModelDownloadError("offline")))
        assert finish(client, add_source(tmp_path))["status"] == "done"


class TestFailures:
    @pytest.mark.parametrize(
        ("error", "code"),
        [
            (JobError("no_speech", "x"), "no_speech"),
            (models.ModelDownloadError("x"), "model_download_failed"),
            (ffmpeg.FFmpegError("x", command=[]), "ffmpeg_failed"),
            (ffmpeg.FFmpegError("x", command=[], stderr="No space left on device"), "disk_full"),
            (OSError(errno.ENOSPC, "x"), "disk_full"),
            (ValueError(SECRET_WORDS), "internal"),
        ],
    )
    def test_every_failure_has_a_code(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
        error: Exception,
        code: str,
    ) -> None:
        monkeypatch.setattr(transcribe, "transcribe", raising(error))
        with caplog.at_level(logging.DEBUG):
            job = finish(client, add_source(tmp_path, title=SECRET_WORDS))
        assert (job["status"], job["error_code"]) == ("failed", code)
        assert job["current_stage"] == "transcribe"
        assert SECRET_WORDS not in job["error"]
        assert SECRET_WORDS not in caplog.text

    def test_the_source_file_is_gone(self, client: TestClient, tmp_path: Path) -> None:
        job = finish(client, add_source(tmp_path, path=str(tmp_path / "gone.mp4")))
        assert job["error_code"] == "media_missing"

    def test_nothing_long_enough(self, client: TestClient, tmp_path: Path) -> None:
        client.put("/api/settings", json={"clips": {"min_duration_s": 70}})
        assert finish(client, add_source(tmp_path))["error_code"] == "no_clips"

    def test_a_key_that_disappears_after_the_start(
        self,
        client: TestClient,
        tmp_path: Path,
        fake_keyring,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def remove_key(*_: Any, **__: Any) -> Transcript:
            client.delete("/api/settings/secrets/anthropic")
            return spoken()

        monkeypatch.setattr(transcribe, "transcribe", remove_key)
        use_anthropic(client, model="m", key="sk-test", accepted=True)
        assert finish(client, add_source(tmp_path))["error_code"] == "ai_no_key"

    def test_an_unreachable_provider_is_not_called_no_clips(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        ollama = {"model": "some:7b", "base_url": "http://127.0.0.1:9"}
        client.put(
            "/api/settings", json={"active_provider": "ollama", "providers": {"ollama": ollama}}
        )
        assert finish(client, add_source(tmp_path))["error_code"] == "ai_ollama_unreachable"

    def test_a_failure_does_not_stop_the_next_job(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(transcribe, "transcribe", raising(RuntimeError("x")))
            finish(client, add_source(tmp_path))
        assert finish(client, add_source(tmp_path))["status"] == "done"


class TestBeforeTheStart:
    """What surely fails, or needs a word with the user first, does not start."""

    def refusal(self, client: TestClient, tmp_path: Path) -> dict[str, Any]:
        response = client.post("/api/jobs", json={"source_id": add_source(tmp_path).id})
        assert response.status_code == 409, response.text
        assert store.list_jobs() == []
        return response.json()["detail"]

    @pytest.mark.parametrize("provider", ["anthropic", "openai", "gemini"])
    def test_a_cloud_service_needs_the_notice(
        self, idle_client: TestClient, tmp_path: Path, provider: str
    ) -> None:
        idle_client.put("/api/settings", json={"active_provider": provider})
        detail = self.refusal(idle_client, tmp_path)
        assert (detail["code"], detail["provider"]) == ("ai_notice_required", provider)
        assert detail["server"] == addresses.origin(config.DEFAULT_ADDRESSES[provider])

    def test_the_notice_counts_for_one_service(
        self, idle_client: TestClient, tmp_path: Path, fake_keyring
    ) -> None:
        use_anthropic(idle_client, model="m", key="k", accepted=True)
        start(idle_client, add_source(tmp_path))
        idle_client.put("/api/settings", json={"active_provider": "gemini"})
        response = idle_client.post("/api/jobs", json={"source_id": add_source(tmp_path).id})
        assert response.json()["detail"]["code"] == "ai_notice_required"

    @pytest.mark.parametrize("provider", ["ollama", "openai"])
    @pytest.mark.parametrize(
        ("address", "here"),
        [
            ("http://localhost:11434", True),
            ("http://127.0.0.1:1234/v1", True),
            ("http://[::1]:11434", True),
            ("http://localhost.:11434", True),
            ("http://192.168.1.20:11434", False),
            ("http://nas.local:11434", False),
            ("https://ollama.example.com", False),
            ("https://localhost.example.com", False),
            ("https://8.8.8.8", False),
        ],
    )
    def test_only_a_server_on_this_computer_needs_no_notice(
        self,
        idle_client: TestClient,
        tmp_path: Path,
        fake_keyring,
        provider: str,
        address: str,
        here: bool,
    ) -> None:
        idle_client.put("/api/settings/secrets/openai", json={"value": "k"})
        chosen = {provider: {"model": "m", "base_url": address}}
        idle_client.put("/api/settings", json={"active_provider": provider, "providers": chosen})
        response = idle_client.post("/api/jobs", json={"source_id": add_source(tmp_path).id})
        assert response.status_code == (201 if here else 409), response.text

    @pytest.mark.parametrize("name", ["openai", "ollama"])
    def test_the_notice_counts_for_one_server(
        self, idle_client: TestClient, tmp_path: Path, fake_keyring, name: str
    ) -> None:
        def use(address: str) -> dict[str, Any]:
            chosen = {name: {"model": "m", "base_url": address}}
            change = {"active_provider": name, "providers": chosen}
            idle_client.put("/api/settings", json=change)
            idle_client.put("/api/settings/secrets/openai", json={"value": "k"})
            settings: dict[str, Any] = idle_client.get("/api/settings").json()
            return settings["ai_receivers"][name]

        def starts() -> bool:
            body = {"source_id": add_source(tmp_path).id}
            return idle_client.post("/api/jobs", json=body).status_code == 201

        first = use("https://ai.example/v1")
        assert first == {"server": "https://ai.example", "needs_notice": True}
        agreed = {"general": {"ai_notice_accepted": [first["server"]]}}
        idle_client.put("/api/settings", json=agreed)
        assert starts()

        assert use("https://other.example/v1")["needs_notice"] is True
        assert not starts()

        # The same server again, also with another path.
        assert use("https://ai.example/v2")["needs_notice"] is False
        assert starts()

    def test_an_agreement_from_an_older_version_counts_for_the_address_of_then(
        self, idle_client: TestClient, tmp_path: Path, fake_keyring
    ) -> None:
        old = config.load().model_dump(mode="json")
        old["general"]["ai_notice_accepted"] = ["openai"]
        old["providers"]["openai"] = {"model": "m", "base_url": "https://ai.example/v1"}
        old["active_provider"] = "openai"
        paths.config_path().write_text(json.dumps(old))

        def receiver() -> dict[str, Any]:
            settings: dict[str, Any] = idle_client.get("/api/settings").json()
            return settings["ai_receivers"]["openai"]

        assert receiver() == {"server": "https://ai.example", "needs_notice": False}
        for address in ("https://other.example/v1", None):
            chosen = {"openai": {"base_url": address}}
            idle_client.put("/api/settings", json={"providers": chosen})
            assert receiver()["needs_notice"] is True

    @pytest.mark.parametrize(
        ("key", "code"), [(None, "ai_no_key"), ("sk-test", "ai_model_missing")]
    )
    def test_missing_ai_settings(
        self, idle_client: TestClient, tmp_path: Path, fake_keyring, key: str | None, code: str
    ) -> None:
        use_anthropic(idle_client, model="", key=key, accepted=True)
        assert self.refusal(idle_client, tmp_path)["code"] == code

    def test_an_ollama_model_in_the_cloud(self, idle_client: TestClient, tmp_path: Path) -> None:
        chosen = {"ollama": {"model": "large:120b-cloud"}}
        idle_client.put("/api/settings", json={"active_provider": "ollama", "providers": chosen})
        assert self.refusal(idle_client, tmp_path)["code"] == "ai_model_missing"

    def test_a_retry_with_other_settings_is_checked_too(
        self, idle_client: TestClient, tmp_path: Path, fake_keyring
    ) -> None:
        job_id = start(idle_client, add_source(tmp_path))
        store.update_job(job_id, status="failed", error_code="internal")
        use_anthropic(idle_client, model="m", key="k", accepted=False)
        response = idle_client.post(f"/api/jobs/{job_id}/retry")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "ai_notice_required"
        assert idle_client.get(f"/api/jobs/{job_id}").json()["status"] == "failed"

        use_anthropic(idle_client, model="m", key="k", accepted=True)
        retried = idle_client.post(f"/api/jobs/{job_id}/retry").json()
        assert (retried["status"], retried["provider"]) == ("queued", "anthropic")


class TestAnotherAnalysis:
    """The same video again, for example with an AI service this time."""

    def test_keeps_the_earlier_clips_and_the_transcript(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = add_source(tmp_path)
        first = finish(client, source)
        clip = client.get(f"/api/jobs/{first['id']}/clips").json()[0]
        client.patch(f"/api/clips/{clip['id']}", json={"title": "Mine", "status": "kept"})
        monkeypatch.setattr(transcribe, "transcribe", raising(AssertionError("again")))

        second = finish(client, source)

        assert second["status"] == "done", second
        assert second["id"] != first["id"]
        kept = client.get(f"/api/jobs/{first['id']}/clips").json()[0]
        assert (kept["id"], kept["title"], kept["status"]) == (clip["id"], "Mine", "kept")
        listed = client.get("/api/jobs").json()
        assert [job["id"] for job in listed] == [second["id"], first["id"]]
        assert [job["approved_count"] for job in listed] == [0, 1]

    @pytest.mark.parametrize("change", ["model", "language", "file", "subtitles"])
    def test_transcribes_again_when_the_result_would_differ(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
    ) -> None:
        source = add_source(tmp_path)
        finish(client, source)
        if change == "model":
            client.put("/api/settings", json={"whisper": {"model": "tiny"}})
        elif change == "language":
            client.put("/api/settings", json={"whisper": {"language": "en"}})
        elif change == "file":
            store.update_source(replace(source, file_changed_at="2099-01-01T00:00:00+00:00"))
        else:
            store.update_source(replace(source, subtitles_path=str(tmp_path / "gone.srt")))
        monkeypatch.setattr(transcribe, "transcribe", raising(JobError("no_speech", "again")))

        again = finish(client, source)

        expected = "bad_subtitles" if change == "subtitles" else "no_speech"
        assert again["error_code"] == expected


class TestRetry:
    def test_retry_uses_corrected_settings_and_earlier_results(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ollama = {"model": "some:7b", "base_url": "http://127.0.0.1:9"}
        client.put(
            "/api/settings", json={"active_provider": "ollama", "providers": {"ollama": ollama}}
        )
        failed = finish(client, add_source(tmp_path))
        assert failed["error_code"] == "ai_ollama_unreachable"

        client.put("/api/settings", json={"active_provider": "quick"})
        monkeypatch.setattr(transcribe, "transcribe", raising(AssertionError("again")))
        assert client.post(f"/api/jobs/{failed['id']}/retry").status_code == 200
        job = wait_for(client, failed["id"], "done", "failed")
        assert job["status"] == "done", job
        assert job["error"] is None
        assert job["provider"] == "quick"

    def test_a_retry_listens_again_in_another_language(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ollama = {"model": "some:7b", "base_url": "http://127.0.0.1:9"}
        client.put(
            "/api/settings", json={"active_provider": "ollama", "providers": {"ollama": ollama}}
        )
        failed = finish(client, add_source(tmp_path))
        assert failed["error_code"] == "ai_ollama_unreachable"
        client.put(
            "/api/settings", json={"active_provider": "quick", "whisper": {"language": "en"}}
        )
        monkeypatch.setattr(transcribe, "transcribe", raising(JobError("no_speech", "again")))
        client.post(f"/api/jobs/{failed['id']}/retry")
        job = wait_for(client, failed["id"], "done", "failed")
        assert job["error_code"] == "no_speech"

    def test_a_damaged_transcript_is_not_taken_over(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        source = add_source(tmp_path)
        first = finish(client, source)
        file = paths.job_work_dir(first["id"]) / "transcript.json"
        file.write_bytes(bytes(file.stat().st_size))
        assert finish(client, source)["status"] == "done"

    def test_with_clips_the_settings_stay(self, idle_client: TestClient, tmp_path: Path) -> None:
        source = add_source(tmp_path)
        settings = Settings(active_provider="ollama").model_dump(mode="json")
        job = store.create_job(
            Job(
                id=new_id(),
                source_id=source.id,
                status="failed",
                provider="ollama",
                settings=settings,
            )
        )
        store.replace_clips(job.id, [Clip(id=new_id(), job_id=job.id, start_s=0, end_s=30)])
        body = idle_client.post(f"/api/jobs/{job.id}/retry").json()
        assert (body["status"], body["provider"]) == ("queued", "ollama")

    @pytest.mark.parametrize("status", ["queued", "running", "done"])
    def test_only_stopped_jobs(self, idle_client: TestClient, tmp_path: Path, status: Any) -> None:
        job = store.create_job(Job(new_id(), add_source(tmp_path).id, status=status))
        assert idle_client.post(f"/api/jobs/{job.id}/retry").status_code == 409


class TestFullDisk:
    @pytest.fixture
    def disk(self, monkeypatch: pytest.MonkeyPatch) -> dict[str, bool]:
        """Nothing can be written to the jobs while ``full`` is set."""
        state = {"full": False}
        update_job = store.update_job

        def update(*args: Any, **fields: Any) -> None:
            if state["full"]:
                error = sqlite3.OperationalError("database or disk is full")
                error.sqlite_errorcode = sqlite3.SQLITE_FULL
                raise error
            update_job(*args, **fields)

        monkeypatch.setattr(store, "update_job", update)
        monkeypatch.setattr(queue_module, "RETRY_S", 0.05)
        return state

    def test_the_queue_survives(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        disk: dict[str, bool],
    ) -> None:
        published: list[Event] = []
        monkeypatch.setattr(events.broker, "publish", published.append)

        def fill(*_: Any, on_progress: Callable[..., None], **__: Any) -> Transcript:
            disk["full"] = True
            on_progress(0.5, None)
            raise AssertionError("not reached")

        with monkeypatch.context() as patch:
            patch.setattr(transcribe, "transcribe", fill)
            job_id = start(client, add_source(tmp_path))
            while not published or published[-1].type != "failed":
                time.sleep(0.01)
        assert published[-1].data["error_code"] == "disk_full"
        # The work is over, so there is nothing to cancel.
        assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 409

        disk["full"] = False
        job = wait_for(client, job_id, "failed")
        assert job["error_code"] == "disk_full"
        assert job["needed_bytes"] > 500_000_000
        assert job["free_bytes"] >= 0
        client.post(f"/api/jobs/{job_id}/retry")
        assert wait_for(client, job_id, "done", "failed")["status"] == "done"

    def test_a_job_that_cannot_be_started_waits(
        self, client: TestClient, tmp_path: Path, disk: dict[str, bool]
    ) -> None:
        disk["full"] = True
        job_id = start(client, add_source(tmp_path))
        time.sleep(0.2)
        assert client.get(f"/api/jobs/{job_id}").json()["status"] == "queued"
        disk["full"] = False
        assert wait_for(client, job_id, "done", "failed")["status"] == "done"

    @pytest.mark.parametrize("error", [StopIteration(), SystemExit(1), MemoryError()])
    def test_strange_exceptions_end_the_job_and_not_the_queue(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        error: BaseException,
    ) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(transcribe, "transcribe", raising(error))
            assert finish(client, add_source(tmp_path))["error_code"] == "internal"
        assert finish(client, add_source(tmp_path))["status"] == "done"


class TestDamagedFiles:
    @pytest.mark.parametrize("name", ["audio.wav", "silences.json", "transcript.json"])
    @pytest.mark.parametrize("content", [b"", b"\x00" * 200, b"null", b'{"words": ['])
    def test_a_damaged_result_is_made_again(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        name: str,
        content: bytes,
    ) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(framing, "crop_path_for", raising(RuntimeError("stop here")))
            job_id = finish(client, add_source(tmp_path))["id"]
        damaged = paths.job_work_dir(job_id) / name
        assert damaged.exists()
        damaged.write_bytes(content)
        client.post(f"/api/jobs/{job_id}/retry")
        job = wait_for(client, job_id, "done", "failed")
        assert job["status"] == "done", job
        assert job["clip_count"] > 0
        assert damaged.read_bytes() != content


class TestCancel:
    def wait_in(
        self, monkeypatch: pytest.MonkeyPatch, module: Any, name: str
    ) -> Callable[[], bool]:
        """Replace one step by one that works until it is cancelled."""
        reached: list[bool] = []

        def work(*_: Any, cancelled: Callable[[], bool], **__: Any) -> Any:
            reached.append(True)
            while not cancelled():
                time.sleep(0.01)
            raise (ffmpeg.Cancelled if module is not transcribe else JobCancelled)("stop")

        monkeypatch.setattr(module, name, work)
        return lambda: bool(reached)

    @pytest.mark.parametrize(
        ("module", "name"),
        [
            (prepare, "extract_audio"),
            (prepare, "detect_silences"),
            (transcribe, "transcribe"),
            (framing, "crop_path_for"),
        ],
    )
    def test_in_every_stage(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        module: Any,
        name: str,
    ) -> None:
        with monkeypatch.context() as patch:
            is_reached = self.wait_in(patch, module, name)
            job_id = start(client, add_source(tmp_path))
            while not is_reached():
                time.sleep(0.01)
            assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 200
            job = wait_for(client, job_id, "cancelled", "failed", "done")
        assert (job["status"], job["error_code"]) == ("cancelled", None)

        client.post(f"/api/jobs/{job_id}/retry")
        assert wait_for(client, job_id, "done", "failed", "cancelled")["status"] == "done"

    def test_while_a_provider_thinks(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[bool] = []

        async def think(*_: Any) -> str:
            asked.append(True)
            await asyncio.sleep(60)
            return ""

        monkeypatch.setattr(OllamaProvider, "_complete", think)
        client.put(
            "/api/settings",
            json={"active_provider": "ollama", "providers": {"ollama": {"model": "m"}}},
        )
        job_id = start(client, add_source(tmp_path))
        while not asked:
            time.sleep(0.01)
        client.post(f"/api/jobs/{job_id}/cancel")
        assert wait_for(client, job_id, "cancelled", "failed")["status"] == "cancelled"

    def test_a_waiting_job_can_be_cancelled_and_retried(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with monkeypatch.context() as patch:
            is_reached = self.wait_in(patch, transcribe, "transcribe")
            first = start(client, add_source(tmp_path))
            while not is_reached():
                time.sleep(0.01)
            second = start(client, add_source(tmp_path))
            waits_for_speech(client, second)
            assert client.post(f"/api/jobs/{second}/cancel").json()["status"] == "cancelled"
            assert client.get(f"/api/jobs/{first}").json()["status"] == "running"
            client.post(f"/api/jobs/{first}/cancel")
            wait_for(client, first, "cancelled")
        client.post(f"/api/jobs/{second}/retry")
        assert wait_for(client, second, "done", "cancelled")["status"] == "done"

    def test_answers_that_were_paid_for_are_kept(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[int] = []
        slow = True

        async def answer(self: OllamaProvider, window: Any, config: Any) -> list[Any]:
            asked.append(window.first_word)
            if slow and len(asked) == 2:
                await asyncio.sleep(60)
            return [
                ClipCandidate(
                    start_word_index=window.first_word,
                    end_word_index=window.first_word + 60,
                    title="t",
                    hook="h",
                    score=80,
                    reason="r",
                )
            ]

        monkeypatch.setattr(OllamaProvider, "detect_highlights", answer)
        long = strong_words(1500)
        monkeypatch.setattr(transcribe, "transcribe", lambda *_, **__: Transcript(words=long))
        client.put(
            "/api/settings",
            json={"active_provider": "ollama", "providers": {"ollama": {"model": "m"}}},
        )
        job_id = start(client, add_source(tmp_path, duration_s=750.0))
        while len(asked) < 2:
            time.sleep(0.01)
        client.post(f"/api/jobs/{job_id}/cancel")
        wait_for(client, job_id, "cancelled")

        slow = False
        client.post(f"/api/jobs/{job_id}/retry")
        assert wait_for(client, job_id, "done", "failed")["status"] == "done"
        assert asked.count(0) == 1
        assert asked[1] == asked[2]

    def test_a_finished_job(self, idle_client: TestClient, tmp_path: Path) -> None:
        job = store.create_job(Job(new_id(), add_source(tmp_path).id, status="done"))
        response = idle_client.post(f"/api/jobs/{job.id}/cancel")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "job_not_active"

    def test_closing_the_app_keeps_the_job(
        self, trendknip_home: Path, pipeline: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with monkeypatch.context() as patch:
            is_reached = self.wait_in(patch, transcribe, "transcribe")
            with make_client() as first:
                job_id = start(first, add_source(tmp_path))
                while not is_reached():
                    time.sleep(0.01)
            stopped = store.get_job(job_id)
            assert stopped is not None and stopped.status == "queued"
        with make_client() as second:
            assert wait_for(second, job_id, "done", "failed")["status"] == "done"


class TestEvents:
    @pytest.fixture
    def snapshot_read(self, monkeypatch: pytest.MonkeyPatch) -> threading.Event:
        """Set once the stream is subscribed and has read the state of the job.

        Work that ends earlier is already part of the snapshot, which is right but
        not what these tests are about.
        """
        done = threading.Event()
        respond = jobs_api._respond

        async def spy(*args: Any) -> jobs_api.JobOut:
            job = await respond(*args)
            if events.broker._subscribers.get(job.id):
                done.set()
            return job

        monkeypatch.setattr(jobs_api, "_respond", spy)
        return done

    def test_progress_until_done(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        snapshot_read: threading.Event,
    ) -> None:
        def slow(*_: Any, on_progress: Callable[..., None], **__: Any) -> Transcript:
            assert snapshot_read.wait(10)
            on_progress(0.15, "model_download")
            return spoken()

        monkeypatch.setattr(transcribe, "transcribe", slow)
        received = read_events(client, start(client, add_source(tmp_path)))
        names = [name for name, _ in received]
        assert names[0] == "snapshot"
        assert received[0][1]["source"]["title"] == "Titel"
        assert names[-1] == "done"
        progress = [data for name, data in received if name == "progress"]
        # Not necessarily the first: the stream may open while media is still prepared.
        assert {
            "stage": "transcribe",
            "stage_progress": 0.15,
            "overall": pytest.approx(0.14),
            "detail": "model_download",
            "seconds_left": None,
            "thinking": None,
        } in progress
        assert progress[-1]["stage"] == "captions"
        overall = [data["overall"] for data in progress]
        assert overall == sorted(overall)
        assert overall[-1] == 1

    def test_failed_has_the_code(
        self,
        client: TestClient,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        snapshot_read: threading.Event,
    ) -> None:
        def fail(*_: Any, **__: Any) -> Transcript:
            assert snapshot_read.wait(10)
            raise JobError("no_speech", "Nothing was said.")

        monkeypatch.setattr(transcribe, "transcribe", fail)
        received = read_events(client, start(client, add_source(tmp_path)))
        assert received[-1] == (
            "failed",
            {"error_code": "no_speech", "error": "Nothing was said."},
        )

    def test_a_finished_job_gives_its_state_and_ends(
        self, idle_client: TestClient, tmp_path: Path
    ) -> None:
        job = store.create_job(Job(new_id(), add_source(tmp_path).id, status="done"))
        ((name, data),) = read_events(idle_client, job.id)
        assert (name, data["status"]) == ("snapshot", "done")

    async def test_a_slow_reader_still_gets_the_end(self) -> None:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        with broker.subscribe("job") as received:
            for _ in range(events.QUEUE_SIZE * 2):
                broker.publish(Event("progress", "job"))
            broker.publish(Event("done", "job"))
            await asyncio.sleep(0.05)
            names = [event.type async for event in received]
        assert names[-1] == "done"
        assert broker._subscribers == {}


class TestRoutes:
    def test_unknown_jobs_and_sources(self, idle_client: TestClient) -> None:
        response = idle_client.post("/api/jobs", json={"source_id": "nope"})
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "source_not_found"
        for method, path in [
            ("GET", ""),
            ("GET", "/events"),
            ("POST", "/cancel"),
            ("POST", "/retry"),
        ]:
            response = idle_client.request(method, f"/api/jobs/nope{path}")
            assert response.status_code == 404
            assert response.json()["detail"]["code"] == "job_not_found"

    def test_newest_first(self, idle_client: TestClient, tmp_path: Path) -> None:
        source = add_source(tmp_path)
        for day in (1, 2):
            store.create_job(Job(f"job{day}", source.id, created_at=f"2026-01-0{day}T00:00:00"))
        jobs = idle_client.get("/api/jobs").json()
        assert [job["id"] for job in jobs] == ["job2", "job1"]
        assert jobs[0]["source"]["id"] == source.id

    def test_every_project_is_listed_quickly(self, idle_client: TestClient) -> None:
        for number in range(500):
            source = Source(id=f"s{number}", type="upload", path="", title=f"Video {number}")
            store.create_source(source)
            store.create_job(Job(f"j{number}", source.id, status="done"))
        rights.choose(source, "own")
        store.replace_clips("j499", [Clip(id="c", job_id="j499", start_s=0, end_s=1)])

        begin = time.monotonic()
        jobs = idle_client.get("/api/jobs").json()
        sources = idle_client.get("/api/sources").json()
        # Generous for a busy computer. A query per project takes far longer.
        assert time.monotonic() - begin < 2

        assert (len(jobs), len(sources)) == (500, 500)
        assert (jobs[0]["id"], jobs[0]["clip_count"], jobs[1]["clip_count"]) == ("j499", 1, 0)
        assert jobs[0]["source"]["rights"]["basis"] == "own"
        assert sources[0]["rights"]["basis"] == "own"
        assert sources[1]["rights"] is None


def test_the_key_never_reaches_the_job(
    client: TestClient, tmp_path: Path, fake_keyring, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(self: AnthropicProvider, system: str, user: str) -> str:
        assert self.api_key == "sk-secret-value"
        raise RuntimeError(self.api_key)

    monkeypatch.setattr(AnthropicProvider, "_complete", fail)
    use_anthropic(client, model="m", key="sk-secret-value", accepted=True)
    job = finish(client, add_source(tmp_path))
    assert job["error_code"] == "ai_bad_answer"
    assert "sk-secret-value" not in json.dumps(job)
    stored = store.get_job(job["id"])
    assert stored is not None and "sk-secret-value" not in json.dumps(stored.settings)


def test_one_analysis_can_do_without_the_ai(idle_client: TestClient, tmp_path: Path) -> None:
    """The chosen AI has no key, no model, and no agreement, and stays chosen."""
    idle_client.put("/api/settings", json={"active_provider": "anthropic"})
    body = {"source_id": add_source(tmp_path).id, "without_ai": True}
    response = idle_client.post("/api/jobs", json=body)
    assert (response.status_code, response.json()["provider"]) == (201, "quick")
    assert idle_client.get("/api/settings").json()["active_provider"] == "anthropic"
