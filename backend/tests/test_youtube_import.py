"""Import with yt-dlp, against an imitation and against a local server.

Nothing here contacts YouTube.
"""

from __future__ import annotations

import asyncio
import errno
import functools
import http.server
import io
import json
import re
import subprocess
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client
from media_files import make_video

import trendknip
from trendknip import models, paths, rights
from trendknip.config import Settings
from trendknip.db import connection, rights_store, store
from trendknip.db.models import Clip, Job, Source, new_id
from trendknip.importers import (
    ImportFailed,
    ImportRequest,
    run_import,
    youtube_ytdlp,
    ytdlp_engine,
    ytdlp_worker,
)
from trendknip.jobs.queue import queue
from trendknip.pipeline import framing, prepare, transcribe
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.updates import ytdlp

FAKE_YTDLP = Path(__file__).parent / "fake_ytdlp"


@pytest.fixture
def calls(initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use the imitation. Returns the file that lists every call to it."""
    path = tmp_path / "calls.txt"
    path.touch()
    monkeypatch.setenv("FAKE_YTDLP_CALLS", str(path))
    monkeypatch.setattr(ytdlp, "library", lambda: FAKE_YTDLP)
    enable_youtube_import()
    return path


def new_source(video_id: str = "good-video1") -> Source:
    add_feed_video(video_id)
    return rights.source_for_video(video_id, "own")


async def fetch(source: Source, progress=lambda _: None) -> Source:
    return await run_import(ImportRequest(source=source), progress)


def media(source: Source) -> list[str]:
    folder = paths.source_media_dir(source.id)
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))


class TestDownload:
    async def test_success(self, calls: Path) -> None:
        source = new_source()
        seen: list[float] = []

        result = await fetch(source, progress=seen.append)

        stored = store.get_source(source.id)
        assert stored == result
        assert stored.file_state == "present"
        assert stored.height == 180
        assert stored.size_bytes == Path(stored.path).stat().st_size
        assert media(source) == ["source.mp4", "thumbnail.jpg"]
        assert seen == sorted(seen)
        assert seen[0] == pytest.approx(0.3)
        assert seen[-1] == 1.0
        assert calls.read_text().split() == ["extract", "download"]

    @pytest.mark.parametrize(
        ("video_id", "code"),
        [
            ("bot-check-1", "youtube_refused"),
            ("forbidden-1", "youtube_refused"),
            ("ratelimit-1", "youtube_refused"),
            ("private-001", "video_private"),
            ("members-001", "video_members_only"),
            ("removed-001", "video_unavailable"),
            ("country-001", "video_unavailable"),
            ("drm-video-1", "video_drm"),
            ("age-video-1", "video_age_restricted"),
            ("upcoming-01", "video_is_live"),
            ("live-now-01", "video_is_live"),
            ("no-format-1", "download_failed"),
            ("offline-001", "download_failed"),
            ("other-video", "video_unavailable"),
            ("long-video1", "confirm_large"),
            ("large-video", "confirm_large"),
        ],
    )
    async def test_a_refusal_ends_after_one_attempt(
        self, calls: Path, video_id: str, code: str
    ) -> None:
        source = new_source(video_id)

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == code
        assert calls.read_text().split() == ["extract"]
        assert media(source) == []
        assert store.get_source(source.id) == source
        assert rights_store.get(source.id).basis == "own"

    async def test_a_crash_leaves_no_programs_behind(self, calls: Path) -> None:
        source = new_source("crash-video")

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "download_failed"
        attempt, child = calls.read_text().split()
        assert attempt == "extract"

        def state() -> str:
            ps = ["ps", "-o", "state=", "-p", child]
            return subprocess.run(ps, capture_output=True, text=True, check=False).stdout.strip()

        # A killed process can take a moment to disappear on a busy computer.
        deadline = time.monotonic() + 5
        while state() not in ("", "Z") and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        assert state() in ("", "Z")

    async def test_confirmed_large_video(self, calls: Path) -> None:
        source = new_source("long-video1")
        rights.check_start(source, confirm_large=True)

        assert (await fetch(source)).file_state == "present"

    async def test_real_size_is_compared_with_free_space(self, calls: Path) -> None:
        source = new_source("huge-video1")
        rights_store.confirm_large(source.id)

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "disk_full"

    async def test_an_unreadable_result_is_not_accepted(self, calls: Path) -> None:
        source = new_source("bad-file-01")

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "download_failed"
        assert media(source) == []

    async def test_a_full_disk_at_the_very_start(
        self, calls: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = new_source()
        real = Path.mkdir

        def mkdir(self: Path, *args: object, **kwargs: object) -> None:
            if self.name == youtube_ytdlp.PARTIAL_FOLDER:
                raise OSError(errno.ENOSPC, "No space left on device")
            real(self, *args, **kwargs)

        monkeypatch.setattr(Path, "mkdir", mkdir)

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "disk_full"

    async def test_existing_clips_need_the_same_video(self, calls: Path) -> None:
        source = replace(new_source(), duration_s=30.0, file_state="removed")
        store.update_source(source)
        job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
        store.replace_clips(job.id, [Clip(id=new_id(), job_id=job.id, start_s=20, end_s=30)])

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "file_mismatch"
        assert media(source) == []

    async def test_one_download_at_a_time(self, calls: Path) -> None:
        source = new_source()
        with ytdlp_engine.in_use:
            waiting = asyncio.create_task(fetch(source))
            await asyncio.sleep(0.5)
            assert calls.read_text() == ""
        await waiting
        assert "download" in calls.read_text()

    async def test_the_log_has_the_code_but_not_the_text(
        self, calls: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        with pytest.raises(ImportFailed):
            await fetch(new_source("removed-001"))

        assert "yt-dlp stopped with video_unavailable." in caplog.text
        assert "uploader" not in caplog.text


class TestPermission:
    async def test_checks_again_after_waiting_for_another_download(self, calls: Path) -> None:
        source = new_source()
        with ytdlp_engine.in_use:
            waiting = asyncio.create_task(fetch(source))
            await asyncio.sleep(0.5)
            paths.config_path().unlink()

        with pytest.raises(rights.RightsError) as error:
            await waiting

        assert error.value.code == "file_required"
        assert calls.read_text() == ""
        assert not ytdlp_engine.in_use.locked()

    async def test_no_download_when_the_licence_was_withdrawn(self, calls: Path) -> None:
        add_feed_video("good-video1", license="creativeCommon")
        source = rights.source_for_video("good-video1", "creative_commons")
        with connection() as conn:
            conn.execute("UPDATE feed_videos SET license = 'youtube'")

        with pytest.raises(rights.RightsError) as error:
            await fetch(source)

        assert error.value.code == "license_not_cc"
        assert calls.read_text() == ""

    async def test_no_download_without_rights(self, calls: Path) -> None:
        source = store.create_source(
            Source(
                id=new_id(), type="youtube", path="", video_id="good-video1", file_state="pending"
            )
        )

        with pytest.raises(rights.RightsError) as error:
            await fetch(source)

        assert error.value.code == "rights_required"
        assert calls.read_text() == ""

    async def test_no_download_when_the_module_is_off(self, calls: Path) -> None:
        paths.config_path().unlink()

        with pytest.raises(rights.RightsError) as error:
            await fetch(new_source())

        assert error.value.code == "file_required"
        assert calls.read_text() == ""

    def test_only_a_job_can_ask_for_a_download(self) -> None:
        """The feed and its schedule never do. A request without a path is a download."""
        package = Path(trendknip.__file__).parent
        users = {
            path.relative_to(package).as_posix()
            for path in package.rglob("*.py")
            if re.search(r"ImportRequest\(source=|YoutubeImport\(", path.read_text("utf-8"))
        }

        assert users == {"importers/__init__.py", "pipeline/runner.py"}


class TestOptions:
    """The rule from SPECIFICATION.md, 7.2: never get around a refusal by YouTube.

    A new option for yt-dlp fails here on purpose. Only add it to the list after
    checking that it does not log in, pretend, or try again.
    """

    REQUEST = {"folder": "/media/x", "ffmpeg_dir": "/ffmpeg", "deno": "/deno"}

    def options(self) -> dict:
        return ytdlp_worker.options(self.REQUEST, lambda _: None)

    def test_exactly_these_options(self) -> None:
        assert set(self.options()) == {
            "allowed_extractors",
            "cachedir",
            "extractor_args",
            "extractor_retries",
            "ffmpeg_location",
            "format",
            "format_sort",
            "fragment_retries",
            "geo_bypass",
            "js_runtimes",
            "logger",
            "merge_output_format",
            "noplaylist",
            "noprogress",
            "outtmpl",
            "paths",
            "postprocessors",
            "progress_hooks",
            "quiet",
            "remote_components",
            "retries",
            "skip_unavailable_fragments",
            "socket_timeout",
            "updatetime",
        }

    def test_values_that_matter(self) -> None:
        options = self.options()

        assert options["allowed_extractors"] == ["youtube"]
        assert options["noplaylist"] is True
        assert options["geo_bypass"] is False
        assert options["remote_components"] == []
        assert options["cachedir"] is False
        assert {options[k] for k in ("retries", "extractor_retries", "fragment_retries")} == {0}
        assert options["js_runtimes"] == {"deno": {"path": "/deno"}}
        assert options["paths"] == {"home": "/media/x"}
        assert options["extractor_args"]["youtube"].keys() == {"player_client", "fetch_pot"}
        assert options["extractor_args"]["youtube"]["fetch_pot"] == ["never"]

    def test_no_forbidden_option_anywhere_in_the_code(self) -> None:
        forbidden = (
            "cookiefile",
            "cookiesfrombrowser",
            "cookies_from_browser",
            "po_token",
            "usenetrc",
            "netrc_location",
            "ap_username",
            "videopassword",
            "impersonate",
            "geo_verification_proxy",
            "geo_bypass_country",
            "allow_unplayable_formats",
            "source_address",
            "http_headers",
            "client_certificate",
        )
        package = Path(trendknip.__file__).parent
        files = [*package.glob("importers/*.py"), *package.glob("updates/*.py")]

        assert files
        for path in files:
            text = path.read_text(encoding="utf-8")
            assert [word for word in forbidden if word in text] == [], path.name

    def test_real_yt_dlp_loads_one_extractor_and_no_plugins(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("YTDLP_NO_PLUGINS", "1")
        from yt_dlp import YoutubeDL
        from yt_dlp.globals import plugin_ies

        request = {"folder": str(tmp_path), "ffmpeg_dir": "", "deno": ytdlp_engine.find_deno_bin()}
        with YoutubeDL(ytdlp_worker.options(request, lambda _: None)) as ydl:
            ydl.add_info_extractor(ytdlp_worker.one_attempt())
            assert list(ydl._ies) == ["Youtube"]
            assert not ydl.params.get("proxy")
            assert ydl._js_runtimes["deno"].info.supported
        assert plugin_ies.value == {}


def refused(reason: str, status: str = "LOGIN_REQUIRED") -> dict:
    return {"status": status, "reason": reason}


BOT = refused("Sign in to confirm you\u2019re not a bot")
AGE = refused("Sign in to confirm your age")
WARNING = refused("Viewer discretion is advised", "CONTENT_CHECK_REQUIRED")
PLAYABLE = {"status": "OK"}


class TestOneAttempt:
    """What the real yt-dlp asks YouTube, with every network call replaced."""

    def look_up(
        self, page: dict, player: dict, answer=None
    ) -> tuple[str | None, ytdlp_worker.Rehearsal]:
        rehearsal = ytdlp_worker.Rehearsal(page, player)
        if answer:
            original = rehearsal._answer
            rehearsal._answer = lambda request: answer(request) or original(request)
        request = {"folder": "/", "ffmpeg_dir": "", "deno": ytdlp_engine.find_deno_bin()}
        return rehearsal.run(request), rehearsal

    def test_a_playable_video_is_asked_for_once(self) -> None:
        code, rehearsal = self.look_up(PLAYABLE, PLAYABLE)

        assert code is None
        assert rehearsal.asked == ["TVHTML5"]

    @pytest.mark.parametrize(
        ("answer", "code"),
        [
            (BOT, "youtube_refused"),
            (AGE, "video_age_restricted"),
            (WARNING, "video_content_warning"),
            (refused("Please sign in"), "youtube_refused"),
            (refused("Private video"), "video_private"),
            (refused("", "AGE_CHECK_REQUIRED"), "video_age_restricted"),
            (refused("", "ERROR"), "video_unavailable"),
            (refused("Something new", "UNPLAYABLE"), "video_unavailable"),
            (refused("Something new", "SOMETHING_NEW"), "youtube_refused"),
            (refused("Offline", "LIVE_STREAM_OFFLINE"), "video_is_live"),
        ],
    )
    def test_stops_at_the_first_refusal(self, answer: dict, code: str) -> None:
        on_page, first = self.look_up(answer, PLAYABLE)
        by_player, second = self.look_up(PLAYABLE, answer)

        assert (on_page, first.asked) == (code, [])
        assert (by_player, second.asked) == (code, ["TVHTML5"])

    @pytest.mark.parametrize("path", ["/watch", "/youtubei/v1/player"])
    def test_a_refusal_by_the_server_stops_too(self, path: str) -> None:
        from yt_dlp.networking.common import Response
        from yt_dlp.networking.exceptions import HTTPError

        requests: list[str] = []

        def answer(request: object) -> None:
            url = getattr(request, "url", request)
            requests.append(url)
            if path in url:
                raise HTTPError(Response(io.BytesIO(b"{}"), url=url, headers={}, status=429))

        code, _ = self.look_up(PLAYABLE, PLAYABLE, answer)

        assert code == "youtube_refused"
        assert path in requests[-1]
        assert sum(path in url for url in requests) == 1

    def test_confirms_nothing_for_the_user(self) -> None:
        _, rehearsal = self.look_up(PLAYABLE, PLAYABLE)

        assert not rehearsal.confirmed

    def test_the_rehearsal_notices_a_yt_dlp_without_our_changes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from yt_dlp.extractor.youtube import YoutubeIE

        monkeypatch.setattr(ytdlp_worker, "one_attempt", YoutubeIE)
        monkeypatch.setattr(ytdlp_worker, "one_client", lambda: ["default"])

        code, rehearsal = self.look_up(PLAYABLE, BOT)

        assert len(rehearsal.asked) == 2
        assert rehearsal.confirmed

    def test_every_other_player_is_ruled_out(self) -> None:
        from yt_dlp.extractor.youtube._base import INNERTUBE_CLIENTS

        chosen, *others = ytdlp_worker.one_client()

        assert not INNERTUBE_CLIENTS[chosen].get("REQUIRE_AUTH")
        assert {name.removeprefix("-") for name in others} == INNERTUBE_CLIENTS.keys() - {chosen}

    def test_does_not_run_without_the_changes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from yt_dlp.extractor.youtube import YoutubeIE

        monkeypatch.delattr(YoutubeIE, "_extract_player_response")

        with pytest.raises(RuntimeError, match="_extract_player_response"):
            ytdlp_worker.one_attempt()


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("[youtube] aDRMx123456: Unable to download webpage: timed out", "download_failed"),
        ("[youtube] x: This video is only available to Music Premium members", "video_paid"),
        ("[youtube] x: This video requires payment to watch", "video_paid"),
        ("[youtube] x: Video unavailable. This video is private", "video_private"),
        (
            "[youtube] x: The following content is not available on this app. Watch on the latest "
            "version of YouTube",
            "youtube_refused",
        ),
        (
            "[youtube] x: This video is available to this channel's members on level: Foo",
            "video_members_only",
        ),
        ("[youtube] x: Failed to extract any player response", "download_failed"),
        ("Postprocessing: Error writing trailer: No space left on device", "disk_full"),
        ("[youtube] x: This live stream recording is not available.", "video_unavailable"),
    ],
)
def test_reason_of_a_message(text: str, code: str) -> None:
    assert ytdlp_worker.classify(Exception(f"ERROR: {text}")) == code


@pytest.mark.parametrize(
    ("sizes", "expected"),
    [
        ([(640, 360), (1280, 720), (1920, 1080), (2560, 1440)], "1920x1080"),
        ([(360, 640), (720, 1280), (1080, 1920), (1440, 2560)], "1080x1920"),
        ([(360, 360), (720, 720), (1080, 1080), (1440, 1440)], "1080x1080"),
        ([(360, 640), (480, 854)], "480x854"),
    ],
)
def test_the_short_side_is_at_most_1080(sizes: list, expected: str, tmp_path: Path) -> None:
    from yt_dlp import YoutubeDL

    formats = [
        {
            "format_id": f"{width}x{height}",
            "url": "http://x/v",
            "ext": "mp4",
            "vcodec": codec,
            "acodec": "none",
            "width": width,
            "height": height,
            "tbr": width * height / 500,
        }
        for width, height in sizes
        for codec in ("vp09.00.40.08", "avc1.640028")
    ]
    sound = {"format_id": "a", "url": "http://x/a", "ext": "m4a", "vcodec": "none"}
    info = {
        "id": "x",
        "title": "x",
        "extractor": "youtube",
        "extractor_key": "Youtube",
        "webpage_url": "http://x",
        "formats": [*formats, sound | {"acodec": "mp4a.40.2", "abr": 128}],
    }
    request = {"folder": str(tmp_path), "ffmpeg_dir": "", "deno": ""}
    with YoutubeDL(ytdlp_worker.options(request, lambda _: None)) as ydl:
        chosen = ydl.process_ie_result(info, download=False)

    picture, _ = chosen["requested_formats"]
    assert (f"{picture['width']}x{picture['height']}", picture["vcodec"][:4]) == (expected, "avc1")


class LocalServer(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None: ...


@pytest.fixture
def local_site(tmp_path: Path) -> Iterator[str]:
    folder = tmp_path / "site"
    folder.mkdir()
    make_video(folder / "good-video1.mp4", size="320x180", duration_s=2)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(LocalServer, directory=str(folder))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


class TestRealYtDlp:
    @pytest.fixture(autouse=True)
    def generic(self, initialised_db: int, monkeypatch: pytest.MonkeyPatch, local_site: str):
        script = Path(__file__).with_name("generic_ytdlp_worker.py")
        command = ytdlp_engine._command()
        monkeypatch.setattr(
            ytdlp_engine, "_command", lambda: [*command[:-1], str(script), command[-1]]
        )
        monkeypatch.setattr(rights, "video_url", lambda name: f"{local_site}/{name}.mp4")
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        enable_youtube_import()

    async def test_download_from_a_local_server(self) -> None:
        source = new_source()

        result = await fetch(source)

        assert result.file_state == "present"
        assert (result.width, result.height) == (320, 180)
        assert media(source) == ["source.mp4", "thumbnail.jpg"]

    async def test_missing_video(self) -> None:
        source = new_source("missing-001")

        with pytest.raises(ImportFailed) as error:
            await fetch(source)

        assert error.value.code == "download_failed"
        assert media(source) == []


class TestJob:
    """The whole way through the API and the queue, with a quick analysis."""

    @pytest.fixture
    def client(self, calls: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
        def extract_audio(source: Path, destination: Path, **_: object) -> Path:
            destination.write_bytes(b"audio")
            return destination

        words = [Word("woord." if i % 6 == 5 else "woord", i / 2, i / 2 + 0.4) for i in range(120)]
        spoken = Transcript(words=words, language="nl", model="small")
        monkeypatch.setattr(prepare, "extract_audio", extract_audio)
        monkeypatch.setattr(prepare, "detect_silences", lambda *_, **__: [])
        monkeypatch.setattr(transcribe, "transcribe", lambda *_, **__: spoken)
        monkeypatch.setattr(framing, "crop_path_for", lambda *_, **__: None)
        monkeypatch.setattr(models, "ensure", lambda model_id, **_: Path(model_id))
        with make_client() as test_client:
            yield test_client

    def start(self, client: TestClient, video_id: str) -> tuple[str, str]:
        add_feed_video(video_id)
        source = client.post(f"/api/discover/videos/{video_id}/source", json={"basis": "own"})
        job = client.post("/api/jobs", json={"source_id": source.json()["id"]})
        assert job.status_code == 201, job.text
        return source.json()["id"], job.json()["id"]

    def wait(self, client: TestClient, job_id: str, *statuses: str) -> dict:
        for _ in range(400):
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in (statuses or ("done", "failed", "cancelled")):
                return job
            time.sleep(0.05)
        raise AssertionError(job)

    def wait_for_download(self, calls: Path) -> None:
        for _ in range(200):
            if "download" in calls.read_text():
                return
            time.sleep(0.05)
        raise AssertionError("The download did not start.")

    def test_one_click_gives_clips(self, client: TestClient) -> None:
        source_id, job_id = self.start(client, "good-video1")

        job = self.wait(client, job_id)

        assert (job["status"], job["progress"]) == ("done", 1.0)
        assert job["clip_count"] > 0
        assert job["source"]["file_state"] == "present"
        assert job["source"]["rights"]["basis"] == "own"

    def test_choose_a_file_after_a_refusal_and_continue(
        self, client: TestClient, calls: Path, tmp_path: Path
    ) -> None:
        source_id, job_id = self.start(client, "bot-check-1")
        failed = self.wait(client, job_id)
        assert (failed["status"], failed["error_code"]) == ("failed", "youtube_refused")
        assert failed["current_stage"] == "download"
        assert "cookies" not in failed["error"]

        video = make_video(tmp_path / "own.mp4", duration_s=2)
        chosen = client.post(f"/api/sources/{source_id}/file", json={"path": str(video)})
        assert chosen.status_code == 200, chosen.text
        calls.write_text("")
        assert client.post(f"/api/jobs/{job_id}/retry").status_code == 200

        assert self.wait(client, job_id, "done", "failed")["status"] == "done"
        assert calls.read_text() == ""

    @pytest.mark.parametrize(
        ("error", "code"),
        [
            (OSError(errno.ENOSPC, "No space left on device"), "disk_full"),
            (ValueError("unexpected"), "download_failed"),
        ],
    )
    def test_an_unexpected_error_has_a_code_too(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch, error: Exception, code: str
    ) -> None:
        async def fail(*_: object, **__: object) -> None:
            raise error

        monkeypatch.setattr(youtube_ytdlp, "run_worker", fail)

        _, job_id = self.start(client, "good-video1")

        assert self.wait(client, job_id)["error_code"] == code

    def test_rights_are_checked_again_when_the_job_runs(self, client: TestClient) -> None:
        add_feed_video("good-video1")
        source = rights.source_for_video("good-video1", "own")
        with connection() as conn:
            conn.execute("DELETE FROM source_rights")
        job = store.create_job(
            Job(id=new_id(), source_id=source.id, settings=Settings().model_dump())
        )
        queue.notify()

        assert self.wait(client, job.id)["error_code"] == "rights_required"

    def test_cancel_stops_everything_and_cleans_up(self, client: TestClient, calls: Path) -> None:
        source_id, job_id = self.start(client, "slow-video1")
        self.wait_for_download(calls)

        client.post(f"/api/jobs/{job_id}/cancel")

        assert self.wait(client, job_id)["status"] == "cancelled"
        assert media(store.get_source(source_id)) == []
        assert store.get_source(source_id).file_state == "pending"
        assert not ytdlp_engine.in_use.locked()

    def test_closing_the_app_stops_the_download_and_keeps_the_job(
        self, calls: Path, client: TestClient
    ) -> None:
        source_id, job_id = self.start(client, "slow-video1")
        self.wait_for_download(calls)
        begin = time.monotonic()

        client.__exit__(None, None, None)

        assert time.monotonic() - begin < 3
        assert store.get_job(job_id).status == "queued"
        assert media(store.get_source(source_id)) == []
        client.__enter__()


async def test_worker_stops_when_the_app_is_gone(calls: Path, tmp_path: Path) -> None:
    process = await asyncio.create_subprocess_exec(
        *ytdlp_engine._command(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    request = {
        "action": "download",
        "folder": str(tmp_path),
        "library": str(FAKE_YTDLP),
        "ffmpeg_dir": "",
        "deno": "",
        "url": "https://www.youtube.com/watch?v=slow-video1",
        "video_id": "slow-video1",
        "large_bytes": 1e12,
        "large_duration_s": 1e6,
        "confirmed_large": False,
    }
    process.stdin.write(json.dumps(request).encode() + b"\n")
    await process.stdout.readline()

    process.stdin.close()

    assert await asyncio.wait_for(process.wait(), 10) != 0


def test_partial_files_of_a_crash_are_removed(initialised_db: int) -> None:
    folder = paths.source_media_dir("abc")
    (folder / youtube_ytdlp.PARTIAL_FOLDER).mkdir(parents=True)
    (folder / "source.mp4").write_bytes(b"x")

    youtube_ytdlp.remove_partial_downloads()

    assert [p.name for p in folder.iterdir()] == ["source.mp4"]
