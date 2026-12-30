"""Import with yt-dlp, against an imitation and against a local server.

Nothing here contacts YouTube.
"""

from __future__ import annotations

import asyncio
import functools
import http.server
import json
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from helpers import add_feed_video, enable_youtube_import, make_video

import trendknip
from trendknip import paths, rights
from trendknip.db import rights_store, store
from trendknip.db.models import Job, Source, new_id
from trendknip.importers import youtube_ytdlp, ytdlp_engine, ytdlp_worker
from trendknip.importers.youtube_ytdlp import DownloadCancelled, DownloadFailed, download_stage
from trendknip.jobs.queue import JobQueue
from trendknip.pipeline import runner

FAKE_YTDLP = Path(__file__).parent / "fake_ytdlp"


@pytest.fixture
def calls(initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use the imitation. Returns the file that lists every call to it."""
    path = tmp_path / "calls.txt"
    path.touch()
    monkeypatch.setenv("FAKE_YTDLP_CALLS", str(path))
    monkeypatch.setattr(youtube_ytdlp, "library", lambda: FAKE_YTDLP)
    enable_youtube_import()
    return path


def new_source(video_id: str = "good-video1") -> Source:
    add_feed_video(video_id)
    return rights.source_for_video(video_id, "own")


async def fetch(source: Source, cancelled=lambda: False, progress=lambda _: None) -> Source:
    return await download_stage(source, on_progress=progress, is_cancelled=cancelled)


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
        assert media(source) == ["source.mp4"]
        assert seen == sorted(seen)
        assert seen[0] == pytest.approx(0.3)
        assert seen[-1] == 1.0
        assert calls.read_text().split() == ["extract", "download"]

    async def test_a_present_file_is_not_downloaded_again(self, calls: Path) -> None:
        source = await fetch(new_source())
        calls.write_text("")

        assert await fetch(source) == source
        assert calls.read_text() == ""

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
            ("crash-video", "download_failed"),
            ("other-video", "video_unavailable"),
            ("long-video1", "confirm_large"),
            ("large-video", "confirm_large"),
        ],
    )
    async def test_a_refusal_ends_after_one_attempt(
        self, calls: Path, video_id: str, code: str
    ) -> None:
        source = new_source(video_id)

        with pytest.raises(DownloadFailed) as error:
            await fetch(source)

        assert error.value.code == code
        assert calls.read_text().split() == ["extract"]
        assert media(source) == []
        assert store.get_source(source.id) == source
        assert rights_store.get(source.id).basis == "own"

    async def test_confirmed_large_video(self, calls: Path) -> None:
        source = new_source("long-video1")
        rights.check_start(source, confirm_large=True)

        assert (await fetch(source)).file_state == "present"

    async def test_real_size_is_compared_with_free_space(self, calls: Path) -> None:
        source = new_source("huge-video1")
        rights_store.confirm_large(source.id)

        with pytest.raises(DownloadFailed) as error:
            await fetch(source)

        assert error.value.code == "disk_full"

    async def test_an_unreadable_result_is_not_accepted(self, calls: Path) -> None:
        source = new_source("bad-file-01")

        with pytest.raises(DownloadFailed) as error:
            await fetch(source)

        assert error.value.code == "download_failed"
        assert media(source) == []

    async def test_cancel_stops_everything_and_cleans_up(self, calls: Path) -> None:
        source = new_source("slow-video1")
        started = threading.Event()
        begin = time.monotonic()

        with pytest.raises(DownloadCancelled):
            await fetch(source, started.is_set, progress=lambda _: started.set())

        assert time.monotonic() - begin < 20
        assert media(source) == []
        assert store.get_source(source.id).file_state == "pending"
        assert not ytdlp_engine.in_use.locked()

    async def test_one_download_at_a_time(self, calls: Path) -> None:
        source = new_source()
        with ytdlp_engine.in_use:
            waiting = asyncio.create_task(fetch(source))
            await asyncio.sleep(0.5)
            assert calls.read_text() == ""
        await waiting
        assert "download" in calls.read_text()


class TestPermission:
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

    def test_only_the_download_stage_uses_the_importer(self) -> None:
        """The feed and its schedule can never start a download."""
        package = Path(trendknip.__file__).parent
        users = {
            path.relative_to(package).as_posix()
            for path in package.rglob("*.py")
            if "download_stage" in path.read_text(encoding="utf-8")
            or "YoutubeImporter" in path.read_text(encoding="utf-8")
        }

        assert users == {"importers/youtube_ytdlp.py", "pipeline/runner.py"}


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
        assert "1080" in options["format"]

    def test_player_clients_are_only_taken_away(self) -> None:
        arguments = self.options()["extractor_args"]
        first, *others = arguments["youtube"].pop("player_client")

        assert first == "default"
        assert all(name.startswith("-") for name in others)
        assert arguments == {"youtube": {"fetch_pot": ["never"]}}

    def test_every_client_yt_dlp_falls_back_to_is_excluded(self) -> None:
        """Fails when an update of yt-dlp brings a new way around a refusal."""
        import re

        from yt_dlp.extractor.youtube import _video

        source = Path(_video.__file__).read_text(encoding="utf-8")
        used = re.findall(r"append_client\(f?'(\w+)", source)

        assert used
        assert set(used) <= set(ytdlp_worker.FALLBACK_CLIENTS)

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
            assert list(ydl._ies) == ["Youtube"]
            assert not ydl.params.get("proxy")
            assert ydl._js_runtimes["deno"].info.supported
        assert plugin_ies.value == {}


class LocalServer(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None: ...


@pytest.fixture
def local_site(tmp_path: Path) -> Iterator[str]:
    folder = tmp_path / "site"
    folder.mkdir()
    make_video(folder / "good-video1.mp4")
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
        assert media(source) == ["source.mp4"]

    async def test_missing_video(self) -> None:
        source = new_source("missing-001")

        with pytest.raises(DownloadFailed) as error:
            await fetch(source)

        assert error.value.code == "download_failed"
        assert media(source) == []


class TestJob:
    """The whole way through the queue, with the stages after the download left out."""

    @pytest.fixture(autouse=True)
    def short_pipeline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def no_clips(*_: object) -> list:
            return []

        runner_class = runner.PipelineRunner
        monkeypatch.setattr(
            runner_class, "_stage_prepare", lambda self: Path(self.source.path).resolve(True)
        )
        for name in ("_stage_transcribe", "_load_or_detect_silences", "_stage_captions"):
            monkeypatch.setattr(runner_class, name, lambda *_: None)
        for name in ("_stage_reframe", "_stage_export"):
            monkeypatch.setattr(runner_class, name, lambda *_: {})
        monkeypatch.setattr(runner_class, "_stage_highlights", no_clips)

    async def run(self, job: Job) -> Job:
        await JobQueue()._run_one(job)
        return store.get_job(job.id)

    async def test_choose_a_file_after_a_refusal_and_continue(
        self, calls: Path, tmp_path: Path
    ) -> None:
        from trendknip.api.rights import FileIn, choose_file

        source = new_source("bot-check-1")
        job = store.create_job(Job(id=new_id(), source_id=source.id))

        failed = await self.run(job)
        assert (failed.status, failed.error_code) == ("failed", "youtube_refused")
        assert "cookies" not in failed.error

        video = make_video(tmp_path / "own.mp4")
        await choose_file(source.id, FileIn(path=str(video)))
        calls.write_text("")

        assert (await self.run(failed)).status == "done"
        assert calls.read_text() == ""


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


def test_partial_downloads_of_a_crash_are_removed(initialised_db: int) -> None:
    folder = paths.source_media_dir("abc")
    (folder / youtube_ytdlp.PARTIAL_FOLDER).mkdir(parents=True)
    (folder / "source.mp4").write_bytes(b"x")

    youtube_ytdlp.remove_partial_downloads()

    assert [p.name for p in folder.iterdir()] == ["source.mp4"]
