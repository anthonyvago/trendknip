"""Several projects at once through the API, with every slow part replaced by a wait."""

from __future__ import annotations

import asyncio
import itertools
import logging
import sqlite3
import threading
import time
import wave
from collections import defaultdict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client
from spoken import strong_words

from trendknip import activity, config, links, models, paths, rights
from trendknip.addresses import origin
from trendknip.db import connection, links_store, store
from trendknip.db.models import Job, Source, new_id
from trendknip.errors import JobCancelled
from trendknip.importers import ImportFailed, refusals, youtube_ytdlp
from trendknip.importers.ytdlp_engine import in_use
from trendknip.jobs import lanes
from trendknip.jobs.queue import queue
from trendknip.pipeline import ffmpeg, framing, framing_turns, prepare, transcribe
from trendknip.pipeline.reframe import CropPath
from trendknip.pipeline.runner import JobWorkspace, PipelineRunner
from trendknip.pipeline.transcript import Transcript
from trendknip.providers.gemini_provider import GeminiProvider
from trendknip.providers.ollama_provider import OllamaProvider

#: How long the replaced steps take, in seconds.
SLOW = {"download": 0.6, "prepare": 0.2, "transcribe": 0.5, "ai": 0.6, "reframe": 0.2}


class Work:
    """What runs at the same time, and how long each step takes."""

    def __init__(self) -> None:
        self.seconds = dict.fromkeys(SLOW, 0.0)
        self.now: dict[str, int] = defaultdict(int)
        self.most: dict[str, int] = defaultdict(int)
        self.together: set[frozenset[str]] = set()
        self.order: list[tuple[str, str]] = []
        self.hold = {name: threading.Event() for name in SLOW}
        self._lock = threading.Lock()
        for event in self.hold.values():
            event.set()

    @contextmanager
    def step(self, name: str, who: str) -> Iterator[None]:
        with self._lock:
            self.now[name] += 1
            self.most[name] = max(self.most[name], self.now[name])
            busy = [step for step, count in self.now.items() if count]
            self.together |= {frozenset(pair) for pair in itertools.combinations(busy, 2)}
            self.order.append((name, who))
        try:
            yield
        finally:
            with self._lock:
                self.now[name] -= 1

    def do(self, name: str, who: str, cancelled: Callable[[], bool]) -> None:
        with self.step(name, who):
            deadline = time.monotonic() + self.seconds[name]
            while time.monotonic() < deadline or not self.hold[name].is_set():
                if cancelled():
                    raise JobCancelled("stop")
                time.sleep(0.005)

    async def wait(self, name: str, who: str) -> None:
        with self.step(name, who):
            deadline = time.monotonic() + self.seconds[name]
            while time.monotonic() < deadline or not self.hold[name].is_set():
                await asyncio.sleep(0.005)

    def reached(self, name: str) -> list[str]:
        return [who for step, who in self.order if step == name]


@pytest.fixture
def work(initialised_db: int, monkeypatch: pytest.MonkeyPatch) -> Work:
    work = Work()
    enable_youtube_import()
    monkeypatch.setattr(lanes, "DOWNLOAD_PAUSE_S", 0.0)

    async def download(source: Source, _url: str, progress: Any) -> Source:
        if (error := work_errors.get(source.id)) is not None:
            with work.step("download", source.id):
                raise ImportFailed(error, "refused")
        await work.wait("download", source.id)
        file = paths.source_media_dir(source.id) / "source.mp4"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"video")
        return Source(**{**source.__dict__, "path": str(file), "file_state": "present"})

    def extract_audio(_source: Path, target: Path, *, cancelled: Any, **_: Any) -> Path:
        work.do("prepare", target.parent.name, cancelled)
        with wave.open(str(target), "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", ""))
            audio.writeframes(bytes(320))
        return target

    def speech(audio: Path, *_: Any, cancelled: Any, **__: Any) -> Transcript:
        work.do("transcribe", audio.parent.name, cancelled)
        return Transcript(words=strong_words(120), language="nl", model="small")

    def crop(
        clip: Any, source: Any, _: Any, *, ratio: str, workspace: Any, cancelled: Any, **__: Any
    ) -> CropPath:
        cache = framing._cache_file(clip, source, ratio, workspace)
        if not cache.exists():
            work.do("reframe", clip.job_id, cancelled)
            CropPath(source_width=640, source_height=360).save(cache)
        return CropPath(source_width=640, source_height=360)

    async def answer(*_: Any) -> str:
        await work.wait("ai", "")
        return (
            '{"clips": [{"start_word_index": 0, "payoff_word_index": 60, "title": "t",'
            ' "hook": "h", "score": 80, "reason": "r"}]}'
        )

    work_errors: dict[str, str] = {}
    work.errors = work_errors  # type: ignore[attr-defined]
    monkeypatch.setattr(youtube_ytdlp, "_download", download)
    monkeypatch.setattr("trendknip.importers.make_thumbnail", lambda _: None)
    monkeypatch.setattr("trendknip.importers.previews.get", lambda _: None)
    monkeypatch.setattr(prepare, "extract_audio", extract_audio)
    monkeypatch.setattr(prepare, "detect_silences", lambda *_, **__: [])
    monkeypatch.setattr(transcribe, "transcribe", speech)
    monkeypatch.setattr(framing, "crop_path_for", crop)
    monkeypatch.setattr(models, "ensure", lambda model_id, **_: Path(model_id))
    monkeypatch.setattr(OllamaProvider, "_complete", answer)
    monkeypatch.setattr(GeminiProvider, "_complete", answer)
    return work


@pytest.fixture
def client(work: Work) -> Iterator[TestClient]:
    with make_client() as test_client:
        yield test_client


log = logging.getLogger(__name__)
_numbers = itertools.count()


def new_video(website: str = "youtube") -> Source:
    """A video that still has to be downloaded."""
    number = next(_numbers)
    if website == "youtube":
        video_id = f"video{number:06d}"
        add_feed_video(video_id)
        source = rights.source_for_video(video_id, "own")
    else:
        source = store.create_source(
            Source(
                id=new_id(),
                type="youtube",
                path="",
                title=f"Video {number}",
                url=f"https://{website}/{number}",
                file_state="pending",
                duration_s=60.0,
            )
        )
        rights.choose(source, "own")
    store.update_source(replace(source, has_video=True, width=640, height=360))
    return source


def new_file(tmp_path: Path) -> Source:
    media = tmp_path / "video.mp4"
    media.write_bytes(b"video")
    source = store.create_source(
        Source(
            id=new_id(),
            type="upload",
            path=str(media),
            title="Titel",
            duration_s=60.0,
            width=640,
            height=360,
        )
    )
    rights.choose(source, "own")
    return source


def start(client: TestClient, source: Source) -> str:
    response = client.post("/api/jobs", json={"source_id": source.id})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def state(client: TestClient, job_id: str) -> dict[str, Any]:
    return client.get(f"/api/jobs/{job_id}").json()


def until(condition: Callable[[], Any], timeout_s: float = 15) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def finish(client: TestClient, *job_ids: str) -> list[dict[str, Any]]:
    ended = ("done", "failed", "cancelled")
    until(lambda: all(state(client, job)["status"] in ended for job in job_ids))
    return [state(client, job) for job in job_ids]


def framed(client: TestClient, *job_ids: str) -> None:
    until(lambda: all(state(client, job)["framing"] is None for job in job_ids))


def is_waiting(client: TestClient, job_id: str, stage: str) -> bool:
    job = state(client, job_id)
    return (job["status"], job["current_stage"]) == ("queued", stage)


def use_ai(client: TestClient, provider: str, address: str) -> None:
    client.put(
        "/api/settings",
        json={
            "active_provider": provider,
            "providers": {provider: {"model": config.FREE_GEMINI_MODELS[0], "base_url": address}},
            "general": {"ai_notice_accepted": [origin(address)]},
        },
    )
    if provider == "gemini":
        client.put("/api/settings/secrets/gemini", json={"value": "k"})


class TestOverlap:
    def test_four_projects_take_much_less_time(self, client: TestClient, work: Work) -> None:
        """The question of the owner. Before, a project started when the last one was done."""
        work.seconds = dict(SLOW)
        sites = ("youtube", "one.example.org", "two.example.net", "three.example.com")

        begin = time.monotonic()
        for site in sites:
            job_id = start(client, new_video(site))
            assert finish(client, job_id)[0]["status"] == "done"
            framed(client, job_id)
        before = time.monotonic() - begin

        begin = time.monotonic()
        jobs = [start(client, new_video(site)) for site in sites]
        assert {job["status"] for job in finish(client, *jobs)} == {"done"}
        framed(client, *jobs)
        after = time.monotonic() - begin

        log.warning("Four projects: %.1f s one by one, %.1f s together.", before, after)
        assert after < 0.8 * before
        assert work.most["download"] == 3
        assert work.most["prepare"] <= 2
        assert work.most["transcribe"] == work.most["reframe"] == 1
        assert frozenset(("download", "transcribe")) in work.together
        # Both want the whole computer.
        assert frozenset(("transcribe", "reframe")) not in work.together

    def test_a_waiting_project_already_downloads(self, client: TestClient, work: Work) -> None:
        work.hold["transcribe"].clear()
        first = start(client, new_video())
        until(lambda: work.now["transcribe"])
        others = [start(client, new_video()) for _ in range(3)]
        until(lambda: all(is_waiting(client, job, "transcribe") for job in others))
        assert work.most["download"] == 1  # all from YouTube, so one by one
        assert state(client, first)["status"] == "running"
        assert all(state(client, job)["source"]["file_state"] == "present" for job in others)
        assert all(state(client, job)["progress"] > 0.2 for job in others)
        work.hold["transcribe"].set()
        finish(client, first, *others)
        # First come, first served, in every lane.
        assert work.reached("transcribe") == [first, *others]

    @pytest.mark.parametrize("provider", ["quick", "gemini"])
    def test_the_first_video_is_ready_before_the_last_is_written_out(
        self,
        client: TestClient,
        work: Work,
        fake_keyring: object,
        tmp_path: Path,
        provider: str,
    ) -> None:
        if provider == "gemini":
            use_ai(client, "gemini", "https://ai.example.com/v1")
        work.seconds = {**SLOW, "transcribe": 0.4, "ai": 0.1}
        jobs = [start(client, new_file(tmp_path)) for _ in range(4)]
        finish(client, *jobs)
        framed(client, *jobs)
        every = [
            f"{step} {jobs.index(who) + 1}"
            for step, who in work.order
            if step in ("transcribe", "reframe")
        ]
        steps = [step for step, _ in itertools.groupby(every)]  # one per clip
        assert steps[-1].startswith("reframe")
        if provider == "quick":
            # Each video is finished before the next one is written out.
            # Two prepare at once, so either of the first two can be first.
            numbers = [step.split()[1] for step in steps[::2]]
            assert sorted(numbers) == ["1", "2", "3", "4"]
            wanted = [f"{step} {n}" for n in numbers for step in ("transcribe", "reframe")]
            assert steps == wanted
        else:
            # The service thinks while the next one is written out, and then the first is next.
            assert [step.split()[0] for step in steps[:3]] == ["transcribe"] * 2 + ["reframe"]
            assert steps[2].split()[1] == steps[0].split()[1]

    def test_subtitles_do_not_wait_for_the_speech_recognition(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        work.hold["transcribe"].clear()
        busy, waiting = start(client, new_file(tmp_path)), new_file(tmp_path)
        until(lambda: work.now["transcribe"])
        words = " ".join(word.text for word in strong_words(60))
        subtitles = tmp_path / "text.srt"
        subtitles.write_text(f"1\n00:00:00,000 --> 00:00:30,000\n{words}\n")
        store.update_source(Source(**{**waiting.__dict__, "subtitles_path": str(subtitles)}))
        job_id = start(client, waiting)
        assert finish(client, job_id)[0]["clip_count"] > 0
        # Only the framing ahead of time wants the whole computer too.
        assert state(client, job_id)["framing"]["done"] == 0
        work.hold["transcribe"].set()
        finish(client, busy, job_id)
        assert work.reached("transcribe") == [busy]

    def test_this_one_first(self, client: TestClient, work: Work, tmp_path: Path) -> None:
        work.hold["transcribe"].clear()
        jobs = [start(client, new_file(tmp_path)) for _ in range(3)]
        until(lambda: all(is_waiting(client, job, "transcribe") for job in jobs[1:]))
        line = [(state(client, job)["place"], state(client, job)["waits_for"]) for job in jobs]
        assert line == [(None, None), (1, jobs[0]), (2, jobs[0])]
        assert client.post(f"/api/jobs/{jobs[2]}/first").json()["is_first"]
        assert [state(client, job)["place"] for job in jobs] == [None, 2, 1]
        assert [state(client, job)["is_first"] for job in jobs] == [False, False, True]
        response = client.post(f"/api/jobs/{jobs[0]}/first")
        assert response.json()["detail"]["code"] == "job_not_waiting"
        assert client.post("/api/jobs/unknown/first").status_code == 404
        work.hold["transcribe"].set()
        finish(client, *jobs)
        assert work.reached("transcribe") == [jobs[0], jobs[2], jobs[1]]


class TestSameVideo:
    """Two analyses of one video that still has to be downloaded."""

    @pytest.mark.parametrize("meanwhile", ["nothing", "refused", "module_off"])
    def test_is_downloaded_once(self, client: TestClient, work: Work, meanwhile: str) -> None:
        source = new_video()
        work.hold["download"].clear()
        first = start(client, source)
        until(lambda: work.now["download"])
        second = start(client, source)
        until(lambda: is_waiting(client, second, "download"))
        if meanwhile == "refused":
            refusals.refused(refusals.YOUTUBE)
            work.errors[source.id] = "youtube_refused"  # type: ignore[attr-defined]
        if meanwhile == "module_off":
            client.put("/api/settings", json={"imports": {"youtube_enabled": False}})
        work.hold["download"].set()
        assert [job["status"] for job in finish(client, first, second)] == ["done", "done"]
        assert work.reached("download") == [source.id]

    def test_a_file_that_arrives_just_before_the_wait(
        self, client: TestClient, work: Work, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = new_video()
        refusals.refused(refusals.YOUTUBE)
        needs = PipelineRunner._download_needs

        def slowly(self: PipelineRunner) -> Any:
            need = needs(self)
            file = paths.source_media_dir(source.id) / "source.mp4"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"video")
            store.update_source(replace(self.source, path=str(file), file_state="present"))
            return need

        monkeypatch.setattr(PipelineRunner, "_download_needs", slowly)
        assert finish(client, start(client, source))[0]["status"] == "done"
        assert work.reached("download") == []

    def test_its_link_is_not_looked_up_again(
        self, client: TestClient, work: Work, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = new_video("example.org")
        assert source.url
        links_store.save(links_store.Link(source.url, title="Video", duration_s=60.0))
        asked: list[str] = []

        async def ask(address: Any) -> Any:
            asked.append(address.url)
            raise links.LinkError("site_refused", "no")

        monkeypatch.setattr(links, "_ask", ask)
        work.hold["download"].clear()
        job_id = start(client, source)
        answer = client.post("/api/links/check", json={"url": source.url})
        assert answer.json()["project_job_id"] == job_id
        work.hold["download"].set()
        finish(client, job_id)
        assert asked == []


def subtitles(folder: Path) -> str:
    words = " ".join(word.text for word in strong_words(60))
    file = folder / "text.srt"
    file.write_text(f"1\n00:00:00,000 --> 00:00:30,000\n{words}\n")
    return str(file)


class TestSubtitlesOnTheWay:
    def test_during_the_download(self, client: TestClient, work: Work, tmp_path: Path) -> None:
        source = new_video()
        work.hold["download"].clear()
        job_id = start(client, source)
        until(lambda: work.now["download"])
        path = {"path": subtitles(tmp_path)}
        assert client.post(f"/api/sources/{source.id}/subtitles", json=path).status_code == 200
        work.hold["download"].set()
        finish(client, job_id)
        saved = store.get_source(source.id)
        assert saved is not None and saved.subtitles_path
        assert work.reached("transcribe") == []

    def test_while_waiting_for_speech_recognition(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        work.hold["transcribe"].clear()
        busy, waiting = start(client, new_file(tmp_path)), new_file(tmp_path)
        until(lambda: work.now["transcribe"])
        job_id = start(client, waiting)
        until(lambda: is_waiting(client, job_id, "transcribe"))
        path = {"path": subtitles(tmp_path)}
        assert client.post(f"/api/sources/{waiting.id}/subtitles", json=path).status_code == 200
        work.hold["transcribe"].set()
        finish(client, busy, job_id)
        assert work.reached("transcribe") == [busy]


class TestAI:
    @pytest.mark.parametrize(
        ("provider", "address", "beside_speech", "jobs_at_once"),
        [
            ("ollama", "http://127.0.0.1:11434", False, 1),
            ("ollama", "http://192.168.1.20:11434", True, 1),
            ("gemini", "http://192.168.1.20:1234/v1", True, 1),
            ("gemini", "https://ai.example.com/v1", True, 3),
        ],
    )
    def test_who_shares_what(
        self,
        fake_keyring: object,
        client: TestClient,
        work: Work,
        tmp_path: Path,
        provider: str,
        address: str,
        beside_speech: bool,
        jobs_at_once: int,
    ) -> None:
        use_ai(client, provider, address)
        work.hold["ai"].clear()
        jobs = [start(client, new_file(tmp_path)) for _ in range(5)]
        until(lambda: work.now["ai"] == jobs_at_once)
        if beside_speech:
            until(lambda: len(work.reached("transcribe")) == 5)
            until(lambda: is_waiting(client, jobs[4], "highlights"))
        time.sleep(0.1)
        assert work.now["ai"] == jobs_at_once
        work.hold["ai"].set()
        assert {job["status"] for job in finish(client, *jobs)} == {"done"}
        assert work.most["ai"] <= 3
        assert len(work.reached("ai")) == 5  # every question once
        if not beside_speech:
            assert frozenset(("ai", "transcribe")) not in work.together


class TestRefusal:
    def test_the_next_download_waits_and_other_websites_do_not(
        self, client: TestClient, work: Work, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(refusals, "PAUSE_S", 1.5)
        work.hold["download"].clear()
        refused, next_one = new_video(), new_video()
        work.errors[refused.id] = "youtube_refused"  # type: ignore[attr-defined]
        first, second = start(client, refused), start(client, next_one)
        elsewhere = start(client, new_video("example.org"))
        until(lambda: work.now["download"] == 1)

        assert finish(client, first)[0]["error_code"] == "youtube_refused"
        until(lambda: state(client, second)["paused_until"])
        assert work.reached("download") == [refused.id, state(client, elsewhere)["source_id"]]
        work.hold["download"].set()
        assert {job["status"] for job in finish(client, second, elsewhere)} == {"done"}
        assert state(client, second)["paused_until"] is None

    def test_a_rest_keeps_nothing_else_waiting(self, client: TestClient, work: Work) -> None:
        """Such as closing the app when the work is done, and installing an update."""
        refusals.refused(refusals.YOUTUBE)
        job_id = start(client, new_video())
        until(lambda: state(client, job_id)["paused_until"])
        assert activity.current() == []
        assert client.get("/api/health").json()["busy"] is False
        other = start(client, new_video("example.org"))
        work.hold["transcribe"].clear()
        until(lambda: work.now["transcribe"])
        assert activity.current() == ["analysis"]
        work.hold["transcribe"].set()
        finish(client, other)
        client.post(f"/api/jobs/{job_id}/cancel")

    def test_a_private_video_says_nothing_about_the_next(
        self, client: TestClient, work: Work
    ) -> None:
        private = new_video()
        work.errors[private.id] = "video_private"  # type: ignore[attr-defined]
        first, second = start(client, private), start(client, new_video())
        assert [j["status"] for j in finish(client, first, second)] == ["failed", "done"]

    def test_rights_count_at_the_moment_of_the_download(
        self, client: TestClient, work: Work
    ) -> None:
        work.hold["download"].clear()
        first, waiting = start(client, new_video()), new_video()
        second = start(client, waiting)
        until(lambda: is_waiting(client, second, "download"))
        with connection() as conn:
            conn.execute("DELETE FROM source_rights WHERE source_id = ?", (waiting.id,))
        work.hold["download"].set()
        done, refused = finish(client, first, second)
        assert done["status"] == "done"
        assert refused["error_code"] == "rights_required"
        assert waiting.id not in work.reached("download")


class TestControl:
    def test_cancel_and_delete_in_every_lane(self, client: TestClient, work: Work) -> None:
        for event in work.hold.values():
            event.clear()
        downloading = start(client, new_video())
        queued = start(client, new_video())
        elsewhere = start(client, new_video("example.org"))
        until(lambda: work.now["download"] == 2 and is_waiting(client, queued, "download"))
        jobs = (queued, downloading, elsewhere)
        for job_id in jobs:
            source = f"/api/sources/{state(client, job_id)['source_id']}"
            assert client.delete(source).json()["detail"]["code"] == "busy"
            begin = time.monotonic()
            assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 200
            assert finish(client, job_id)[0]["status"] == "cancelled"
            assert time.monotonic() - begin < 1.5
            assert client.delete(source).status_code == 204
        until(lambda: not queue._active)
        assert activity.current() == []
        assert not in_use.locked()

    def test_a_retry_while_the_old_attempt_still_ends(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        work.hold["transcribe"].clear()
        busy, job_id = (start(client, new_file(tmp_path)) for _ in range(2))
        until(lambda: is_waiting(client, job_id, "transcribe"))
        for _ in range(5):
            # Over at once while it waits, or a moment later when it was just preparing.
            assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 200
            until(lambda: state(client, job_id)["status"] == "cancelled")
            assert client.post(f"/api/jobs/{job_id}/retry").status_code == 200
        work.hold["transcribe"].set()
        assert [job["status"] for job in finish(client, busy, job_id)] == ["done", "done"]
        assert work.reached("transcribe") == [busy, job_id]

    def test_closing_with_several_jobs(self, work: Work, tmp_path: Path) -> None:
        for event in work.hold.values():
            event.clear()
        with make_client() as client:
            work.hold["prepare"].set()
            jobs = [start(client, new_file(tmp_path)) for _ in range(3)]
            jobs.append(start(client, new_video()))
            until(lambda: work.now["transcribe"] and work.now["download"])
            assert activity.current() == ["analysis"]
            begin = time.monotonic()
        assert time.monotonic() - begin < 3
        for job_id in jobs:
            job = store.get_job(job_id)
            assert job is not None and (job.status, job.crashes) == ("queued", 0)
        assert not in_use.locked()

        for event in work.hold.values():
            event.set()
        with make_client() as client:
            assert {job["status"] for job in finish(client, *jobs)} == {"done"}
        # What was ready stays ready.
        assert len(work.reached("prepare")) == 4


def left_behind(tmp_path: Path, status: Any, stage: str, crashes: int = 0) -> str:
    """A job as it is in the database after the app stopped without warning."""
    job = store.create_job(Job(new_id(), new_file(tmp_path).id, provider="quick"))
    store.update_job(job.id, status=status, current_stage=stage, crashes=crashes)
    return job.id


def test_the_order_outlives_the_app(work: Work, tmp_path: Path) -> None:
    jobs = [left_behind(tmp_path, "queued", "transcribe") for _ in range(6)]
    work.hold["transcribe"].clear()
    with make_client() as client:
        until(lambda: work.now["transcribe"])
        # Whoever is ready first gets a free place. Preparing takes no time here, so that is
        # up to the threads. The order counts for the ones that wait.
        busy = work.reached("transcribe")[0]
        waiting = [job for job in jobs if job != busy]
        until(lambda: all(is_waiting(client, job, "transcribe") for job in waiting))
        for job in (waiting[2], waiting[4]):
            assert client.post(f"/api/jobs/{job}/first").status_code == 200
    work.order.clear()
    with make_client() as client:
        until(lambda: work.now["transcribe"])
        first = work.reached("transcribe")[0]
        until(lambda: all(is_waiting(client, j, "transcribe") for j in jobs if j != first))
        work.hold["transcribe"].set()
        finish(client, *jobs)
    wanted = [waiting[4], waiting[2], *(job for job in jobs if job not in (waiting[2], waiting[4]))]
    assert work.reached("transcribe")[1:] == [job for job in wanted if job != first]


def test_a_database_that_is_busy_for_a_while(
    client: TestClient, work: Work, tmp_path: Path
) -> None:
    work.hold["transcribe"].clear()
    jobs = [start(client, new_file(tmp_path)) for _ in range(3)]
    until(lambda: work.now["transcribe"])
    other = sqlite3.connect(paths.db_path())
    other.execute("BEGIN IMMEDIATE")
    work.hold["transcribe"].set()
    time.sleep(6.5)  # longer than a request waits
    other.rollback()
    other.close()
    assert {job["status"] for job in finish(client, *jobs)} == {"done"}


def test_waiting_jobs_keep_no_files_open(client: TestClient, work: Work, tmp_path: Path) -> None:
    folder = Path("/proc/self/fd")
    if not folder.exists():
        pytest.skip("counts open files through /proc")
    work.hold["transcribe"].clear()
    start(client, new_file(tmp_path))
    until(lambda: work.now["transcribe"])
    before = len(list(folder.iterdir()))
    jobs = [start(client, new_file(tmp_path)) for _ in range(30)]
    until(lambda: all(is_waiting(client, job, "transcribe") for job in jobs))
    until(lambda: len(list(folder.iterdir())) < before + 20)
    work.hold["transcribe"].set()
    for job in jobs:
        client.post(f"/api/jobs/{job}/cancel")


def test_no_folder_is_left_of_a_deleted_project(
    client: TestClient, work: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make, gate = JobWorkspace.__init__, threading.Event()

    def late(self: JobWorkspace, job_id: str) -> None:
        gate.wait(5)
        make(self, job_id)

    monkeypatch.setattr(JobWorkspace, "__init__", late)
    source = new_file(tmp_path)
    job_id = start(client, source)
    assert client.post(f"/api/jobs/{job_id}/cancel").json()["status"] == "cancelled"
    assert client.delete(f"/api/sources/{source.id}").status_code == 204
    gate.set()
    until(lambda: not queue._active)
    assert not paths.job_work_dir(job_id).exists()


class TestCrash:
    def test_between_two_steps_a_job_is_not_working(
        self,
        work: Work,
        fake_keyring: object,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A slow keyring used to leave it "running" next to the job that crashes the app."""
        between, go_on = threading.Event(), threading.Event()
        needs = PipelineRunner._highlights_need

        def slow(self: PipelineRunner) -> Any:
            between.set()
            go_on.wait(10)
            return needs(self)

        monkeypatch.setattr(PipelineRunner, "_highlights_need", slow)
        monkeypatch.setattr(lanes, "COMES_BACK_S", 0.0)  # it is slow here on purpose
        jobs = [left_behind(tmp_path, "running", "transcribe") for _ in range(2)]
        work.hold["reframe"].clear()
        with make_client() as client:
            assert between.wait(10)
            until(lambda: len(work.reached("transcribe")) == 2)
            until(lambda: "running" not in [state(client, job)["status"] for job in jobs], 2)
            # Cancelling in that gap is over at once, and stays so.
            answer = client.post(f"/api/jobs/{jobs[0]}/cancel").json()
            assert answer["status"] == "cancelled"
            go_on.set()
            work.hold["reframe"].set()
            assert [job["status"] for job in finish(client, *jobs)] == ["cancelled", "done"]

    def test_who_gets_the_blame(self, work: Work, tmp_path: Path) -> None:
        downloading = left_behind(tmp_path, "running", "download", crashes=1)
        speaking = left_behind(tmp_path, "running", "transcribe")
        guilty = left_behind(tmp_path, "running", "reframe", crashes=1)
        waiting = left_behind(tmp_path, "queued", "transcribe", crashes=1)
        others = (downloading, speaking, waiting)
        work.hold["prepare"].clear()
        with make_client() as client:
            until(lambda: work.now["prepare"] == 1)
            time.sleep(0.1)
            # All three were working at a crash, so each works alone.
            assert work.now["prepare"] == 1
            assert state(client, guilty)["error_code"] == "crashed"
            found = [store.get_job(job_id) for job_id in others]
            assert [job.crashes for job in found if job] == [1, 1, 1]
            work.hold["prepare"].set()
            assert {job["status"] for job in finish(client, *others)} == {"done"}
        assert work.most["prepare"] == 1

    def test_a_download_is_only_blamed_when_nothing_else_worked(
        self, work: Work, tmp_path: Path
    ) -> None:
        job_id = left_behind(tmp_path, "running", "download", crashes=1)
        with make_client() as client:
            assert finish(client, job_id)[0]["error_code"] == "crashed"


class TestFramingAhead:
    """The project is open for use while its clips are still being framed."""

    def ready(self, client: TestClient, work: Work, source: Source) -> str:
        work.hold["reframe"].clear()
        job_id = start(client, source)
        assert finish(client, job_id)[0]["status"] == "done"
        until(lambda: work.now["reframe"])
        return job_id

    def test_says_how_far_it_is_and_holds_up_nothing(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        job_id = self.ready(client, work, new_file(tmp_path))
        total = state(client, job_id)["clip_count"]
        assert state(client, job_id)["framing"] == {"done": 0, "total": total}
        # Closing the app or installing an update loses nothing, so nobody has to wait.
        assert activity.current() == []
        clip = client.get(f"/api/jobs/{job_id}/clips").json()[0]
        assert client.patch(f"/api/clips/{clip['id']}", json={"status": "kept"}).status_code == 200
        work.hold["reframe"].set()
        framed(client, job_id)
        assert len(work.reached("reframe")) == total
        job = store.get_job(job_id)
        assert job is not None and job.framed

    def test_a_rejected_clip_needs_no_framing(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        work.hold["transcribe"].clear()
        busy = start(client, new_file(tmp_path))
        until(lambda: work.now["transcribe"])
        source = new_file(tmp_path)
        store.update_source(replace(source, subtitles_path=subtitles(tmp_path)))
        job_id = start(client, source)
        finish(client, job_id)
        for clip in client.get(f"/api/jobs/{job_id}/clips").json():
            client.patch(f"/api/clips/{clip['id']}", json={"status": "discarded"})
        work.hold["transcribe"].set()
        finish(client, busy)
        framed(client, job_id, busy)
        assert job_id not in work.reached("reframe")

    def test_goes_on_after_closing_the_app(self, work: Work, tmp_path: Path) -> None:
        with make_client() as client:
            job_id = self.ready(client, work, new_file(tmp_path))
            begin = time.monotonic()
        assert time.monotonic() - begin < 3
        job = store.get_job(job_id)
        assert job is not None and (job.status, job.framed) == ("done", False)
        work.hold["reframe"].set()
        with make_client() as client:
            until(lambda: (found := store.get_job(job_id)) is not None and found.framed)
            assert state(client, job_id)["status"] == "done"

    def test_deleting_the_project_stops_it(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        source = new_file(tmp_path)
        job_id = self.ready(client, work, source)
        assert client.delete(f"/api/sources/{source.id}").status_code == 204
        assert work.now["reframe"] == 0
        assert not paths.job_work_dir(job_id).exists()

    def test_the_face_model_stays_while_it_is_used(
        self, client: TestClient, work: Work, tmp_path: Path
    ) -> None:
        self.ready(client, work, new_file(tmp_path))
        answer = client.delete("/api/models/face_landmarker")
        assert answer.json()["detail"]["code"] == "busy"
        work.hold["reframe"].set()

    def test_a_crash_during_it_is_nobody_elses_fault(self, work: Work, tmp_path: Path) -> None:
        jobs = [left_behind(tmp_path, "running", "transcribe", crashes=1) for _ in range(2)]
        note = paths.job_work_dir("another") / "crops" / f"clip{framing_turns.TRYING}"
        note.parent.mkdir(parents=True)
        note.write_text("{}")
        with make_client() as client:
            assert [job["status"] for job in finish(client, *jobs)] == ["done", "done"]
        assert not note.exists()


def test_ffmpeg_that_is_cancelled_counts_as_cancelled(
    client: TestClient, work: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stop(*_: Any, cancelled: Any, **__: Any) -> None:
        while not cancelled():
            time.sleep(0.01)
        raise ffmpeg.Cancelled("stop")

    monkeypatch.setattr(prepare, "extract_audio", stop)
    jobs = [start(client, new_file(tmp_path)) for _ in range(2)]
    until(lambda: all(state(client, job)["status"] == "running" for job in jobs))
    for job in jobs:
        client.post(f"/api/jobs/{job}/cancel")
    assert {job["status"] for job in finish(client, *jobs)} == {"cancelled"}
