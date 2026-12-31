"""A pasted link: the address, the answer, and what yt-dlp may not do on the way.

The real yt-dlp only meets servers on this computer. Nothing here uses the internet.
"""

from __future__ import annotations

import http.server
import json
import subprocess
import sys
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client
from media_files import make_video, run_ffmpeg

from trendknip import app as app_module
from trendknip import links, paths, rights
from trendknip.db import connection, feed_store, links_store, rights_store, store
from trendknip.db.links_store import Link
from trendknip.db.models import Job, Source, new_id
from trendknip.importers import ImportFailed, ImportRequest, run_import, ytdlp_engine, ytdlp_worker
from trendknip.links import Address, LinkError
from trendknip.updates import ytdlp

VIDEO = "abc-DEF_123"
WATCH = f"https://www.youtube.com/watch?v={VIDEO}"
SITE = "https://videos.example.com/watch"


class TestAddress:
    @pytest.mark.parametrize(
        "text",
        [
            WATCH,
            f"  {WATCH}&list=PL123&index=4&t=30s&si=x  ",
            f"http://youtube.com/watch?app=desktop&v={VIDEO}#top",
            f"youtu.be/{VIDEO}?si=tracking",
            f"https://www.youtube.com/shorts/{VIDEO}?feature=share",
            f"https://www.youtube.com/live/{VIDEO}",
            f"https://www.youtube.com/embed/{VIDEO}?start=3",
            f"https://www.youtube-nocookie.com/embed/{VIDEO}",
            f"https://m.youtube.com/watch?v={VIDEO}",
            f"https://music.youtube.com/watch?v={VIDEO}&list=RDAMVM",
            f"HTTPS://WWW.YOUTUBE.COM/watch?v={VIDEO}",
        ],
    )
    def test_every_form_of_youtube_becomes_one_video(self, text: str) -> None:
        assert links.parse(text) == Address(WATCH, VIDEO)

    @pytest.mark.parametrize(
        ("text", "code"),
        [
            ("https://www.youtube.com/playlist?list=PL123", "link_is_playlist"),
            ("https://www.youtube.com/@maker/videos", "link_is_playlist"),
            ("https://www.youtube.com/channel/UC123", "link_is_playlist"),
            ("https://www.youtube.com/embed/videoseries?list=PL1", "link_is_playlist"),
            ("https://www.youtube.com/", "link_not_supported"),
            ("https://www.youtube.com/watch?v=short", "link_not_supported"),
            ("https://www.youtube.com/redirect?q=http://127.0.0.1", "link_not_supported"),
            ("", "bad_link"),
            ("two words", "bad_link"),
            ("ftp://example.com/a.mp4", "bad_link"),
            ("file:///etc/passwd", "bad_link"),
            ("javascript:alert(1)", "bad_link"),
            ("https://user:secret@example.com/a", "bad_link"),
            ("https://youtube.com@evil.example/watch", "bad_link"),
            ("https://example.com:8080/a", "bad_link"),
            ("https://example.com:99999/a", "bad_link"),
            ("https://exa\\mple.com/a", "bad_link"),
            ("https://localhost/a", "bad_link"),
            ("https://printer/a", "bad_link"),
            ("https://nas.local/a", "bad_link"),
            ("https://127.0.0.1/a", "bad_link"),
            ("https://127.1/a", "bad_link"),
            ("https://2130706433/a", "bad_link"),
            ("https://192.168.1.1/a", "bad_link"),
            ("https://169.254.169.254/latest/meta-data", "bad_link"),
            ("https://[::1]/a", "bad_link"),
            ("https://[fd00::1]/a", "bad_link"),
            ("https://example.com/" + "a" * 2000, "bad_link"),
        ],
    )
    def test_refused(self, text: str, code: str) -> None:
        with pytest.raises(LinkError) as error:
            links.parse(text)

        assert error.value.code == code

    @pytest.mark.parametrize(
        ("text", "url"),
        [
            ("example.com/video/1?a=b#t=3", "https://example.com/video/1?a=b"),
            ("http://Example.com:80", "https://example.com/"),
            ("https://vidéos.example/x", "https://xn--vidos-dsa.example/x"),
            ("https://notyoutube.com/watch?v=abc-DEF_123", None),
            ("https://8.8.8.8/a.mp4", None),
        ],
    )
    def test_other_websites(self, text: str, url: str | None) -> None:
        assert links.parse(text) == Address(url or text)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Creative Commons Attribution license (reuse allowed)", "CC BY"),
        ("https://creativecommons.org/licenses/by/4.0/", "CC BY"),
        ("Creative Commons Attribution-ShareAlike 3.0", "CC BY-SA"),
        ("by-sa", "CC BY-SA"),
        ("by", "CC BY"),
        ("https://creativecommons.org/publicdomain/zero/1.0/", "CC0"),
        ("by-nc", None),
        ("by-nd", None),
        ("CC BY-NC-SA 4.0", None),
        ("Creative Commons Attribution-NonCommercial", None),
        ("Creative Commons Attribution-NoDerivatives", None),
        ("Standard YouTube License", None),
        ("Written by me", None),
        ("Creative Commons", None),
        (None, None),
        (5, None),
    ],
)
def test_licence(text: object, name: str | None) -> None:
    assert links.licence_name(text) == name


# --------------------------------------------------------------------------
# The API, with an imitation of yt-dlp
# --------------------------------------------------------------------------


@pytest.fixture
def calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "calls.txt"
    path.touch()
    monkeypatch.setenv("FAKE_YTDLP_CALLS", str(path))
    monkeypatch.setattr(ytdlp, "library", lambda: Path(__file__).parent / "fake_ytdlp")
    return path


@pytest.fixture
def client(
    trendknip_home: Path, calls: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        enable_youtube_import()
        yield test_client


def check(client: TestClient, url: str):
    return client.post("/api/links/check", json={"url": url})


def choose(client: TestClient, link_id: str, basis: str = "own", **extra: str):
    return client.post(f"/api/links/{link_id}/source", json={"basis": basis, **extra})


def code(response) -> str:
    return response.json()["detail"]["code"]


class TestCheck:
    def test_another_website(self, client: TestClient, calls: Path) -> None:
        answer = check(client, "videos.example.com/watch/interview").json()

        assert answer.pop("link_id")
        assert answer == {
            "url": f"{SITE}/interview",
            "site": "videos.example.com",
            "title": "Interview about old clocks",
            "channel": "Example Studio",
            "duration_s": 3600,
            "estimated_bytes": 330_000_000,
            "thumbnail": None,
            "license": None,
            "is_youtube": False,
            "project_job_id": None,
        }
        assert calls.read_text().split() == ["extract"]
        assert list(paths.work_dir().iterdir()) == []

    def test_a_youtube_video_the_feed_does_not_know(self, client: TestClient, calls: Path) -> None:
        answer = check(client, "https://youtu.be/good-video1").json()

        assert (answer["is_youtube"], answer["site"]) == (True, "YouTube")
        assert (answer["title"], answer["channel"]) == ("A talk", "Maker")
        assert answer["url"] == "https://www.youtube.com/watch?v=good-video1"

    def test_a_youtube_video_from_the_feed_needs_no_question(
        self, client: TestClient, calls: Path
    ) -> None:
        add_feed_video(VIDEO, title="From the feed", duration_s=600, license="creativeCommon")

        answer = check(client, f"https://youtu.be/{VIDEO}").json()

        assert calls.read_text() == ""
        assert (answer["title"], answer["license"]) == ("From the feed", "creativeCommon")
        assert answer["estimated_bytes"] == 300_000_000

    @pytest.mark.parametrize(
        ("url", "status", "expected"),
        [
            ("nonsense", 422, "bad_link"),
            (f"{SITE}/refused", 422, "site_refused"),
            (f"{SITE}/unsupported", 422, "link_not_supported"),
            (f"{SITE}/gone", 422, "video_unavailable"),
            ("https://videos.example.com/list/1", 422, "link_is_playlist"),
            ("https://youtu.be/bot-check-1", 422, "youtube_refused"),
            ("https://youtu.be/private-001", 422, "video_private"),
            ("https://youtu.be/live-now-01", 422, "video_is_live"),
        ],
    )
    def test_refusals(
        self, client: TestClient, calls: Path, url: str, status: int, expected: str
    ) -> None:
        response = check(client, url)

        assert (response.status_code, code(response)) == (status, expected)
        assert calls.read_text().count("extract") <= 1
        with connection() as conn:
            assert conn.execute("SELECT count(*) FROM links").fetchone()[0] == 0

    def test_only_with_the_module_on(self, client: TestClient, calls: Path) -> None:
        paths.config_path().unlink()

        response = check(client, f"{SITE}/interview")

        assert (response.status_code, code(response)) == (409, "module_off")
        assert calls.read_text() == ""

    def test_one_at_a_time_and_not_during_an_update(self, client: TestClient) -> None:
        with ytdlp_engine.looking_up:
            busy = check(client, f"{SITE}/interview")
            update = client.post("/api/updates/ytdlp", json={"action": "update"})

        assert (busy.status_code, code(busy)) == (409, "busy")
        assert (update.status_code, code(update)) == (409, "busy")
        assert not ytdlp_engine.in_use.locked()

    def test_the_log_names_nothing(
        self, client: TestClient, caplog: pytest.LogCaptureFixture
    ) -> None:
        check(client, f"{SITE}/refused")
        check(client, f"{SITE}/interview")

        for private in ("example.com", "registered", "clocks", "Studio"):
            assert private not in caplog.text

    def test_checking_again_gives_the_same_link(self, client: TestClient) -> None:
        first, second = (check(client, f"{SITE}/interview").json() for _ in range(2))

        assert first["link_id"] == second["link_id"]


class TestChoice:
    def test_makes_a_source_that_can_start(self, client: TestClient) -> None:
        link = check(client, f"{SITE}/interview").json()

        source = choose(client, link["link_id"], "permission", note="Mail").json()

        assert (source["type"], source["video_id"]) == ("link", None)
        assert (source["file_state"], source["url"]) == ("pending", link["url"])
        assert source["rights"]["basis"] == "permission"
        job = client.post("/api/jobs", json={"source_id": source["id"]})
        assert job.status_code == 201
        assert check(client, link["url"]).json()["project_job_id"] == job.json()["id"]
        assert choose(client, link["link_id"]).json()["id"] == source["id"]

    def test_youtube_keeps_one_project_for_the_feed_and_the_link(self, client: TestClient) -> None:
        link = check(client, "https://youtu.be/good-video1").json()
        source = choose(client, link["link_id"]).json()
        add_feed_video("good-video1")

        other = client.post("/api/discover/videos/good-video1/source", json={"basis": "own"})

        assert (source["type"], source["video_id"]) == ("youtube", "good-video1")
        assert other.json()["id"] == source["id"]

    def test_rights_are_needed_here_too(self, client: TestClient) -> None:
        link = check(client, f"{SITE}/interview").json()

        assert code(choose(client, link["link_id"], "permission")) == "note_required"
        assert code(choose(client, link["link_id"], "creative_commons")) == "license_not_cc"
        assert choose(client, link["link_id"], "none").status_code == 422
        assert store.list_sources() == []

    def test_creative_commons_of_a_website(self, client: TestClient) -> None:
        link = check(client, f"{SITE}/free").json()
        assert link["license"] == "creativeCommon"

        source = choose(client, link["link_id"], "creative_commons").json()

        assert source["rights"]["attribution"] == (
            f'"Interview about old clocks" | Example Studio | {SITE}/free | CC BY-SA'
        )

    def test_a_forgotten_link(self, client: TestClient) -> None:
        response = choose(client, "nope")

        assert (response.status_code, code(response)) == (404, "link_expired")

    def test_a_link_the_feed_forgot(self, client: TestClient) -> None:
        add_feed_video(VIDEO)
        link = check(client, WATCH).json()
        with connection() as conn:
            conn.execute("DELETE FROM feed_videos")

        assert code(choose(client, link["link_id"])) == "link_expired"


class TestKeeping:
    @pytest.fixture(autouse=True)
    def database(self, initialised_db: int) -> None: ...

    def save(self, days_ago: float, page: str = "a", **details: object) -> Link:
        moment = datetime.now(UTC) - timedelta(days=days_ago)
        return links_store.save(
            Link(
                f"{SITE}/{page}",
                title="A talk",
                channel="Studio",
                duration_s=60,
                checked_at=moment.isoformat(timespec="seconds"),
                **details,
            )
        )

    def test_a_link_that_led_to_nothing_is_forgotten_after_a_day(self) -> None:
        old, recent, used = self.save(1.1), self.save(0.9, "b"), self.save(2, "c")
        source = rights.source_for_link(used.id, "own")

        feed_store.cleanup(datetime.now(UTC))

        assert links_store.get(old.id) is None
        assert links_store.get(recent.id)
        assert links_store.get(used.id)
        assert store.get_source(source.id) == source

    def test_after_a_month_a_project_keeps_only_its_own_data(self) -> None:
        link = self.save(0, license="CC BY")
        source = rights.source_for_link(link.id, "creative_commons")

        feed_store.cleanup(datetime.now(UTC) + timedelta(days=31))

        kept = store.get_source(source.id)
        assert links_store.get(link.id) is None
        assert (kept.channel, kept.duration_s) == (None, 0)
        assert (kept.title, kept.url) == ("A talk", link.url)
        assert "Studio" in rights_store.get(source.id).attribution
        # The choice that was valid stays valid.
        assert rights.choose(kept, "creative_commons").attribution

    def test_a_withdrawn_licence_stops_the_download(self) -> None:
        enable_youtube_import()
        source = rights.source_for_link(self.save(0, license="CC BY").id, "creative_commons")
        rights.check_start(source)
        self.save(0)

        with pytest.raises(rights.RightsError) as error:
            rights.check_start(source)

        assert error.value.code == "license_not_cc"

    def test_deleting_a_project_forgets_the_link(self) -> None:
        link = self.save(0)
        source = rights.source_for_link(link.id, "own")

        store.delete_source(source.id)

        assert links_store.get(link.id) is None

    def test_deleting_all_youtube_data_keeps_other_websites(self) -> None:
        other = self.save(0)
        youtube = links_store.save(Link(WATCH, VIDEO, "A talk", "Maker"))

        feed_store.delete_all(datetime.now(UTC))

        assert links_store.get(youtube.id) is None
        assert links_store.get(other.id)


# --------------------------------------------------------------------------
# The real yt-dlp
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("address", "public"),
    [
        ("8.8.8.8", True),
        ("2606:4700::1111", True),
        *((address, False) for address in ("127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.0.1")),
        *(
            (address, False)
            for address in ("169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1")
        ),
        *((address, False) for address in ("::1", "::", "fe80::1%eth0", "fd00::1", "ff02::1")),
        # The same IPv4 addresses inside IPv6.
        *((address, False) for address in ("::ffff:127.0.0.1", "64:ff9b::a00:1", "2002:7f00:1::")),
        ("::ffff:8.8.8.8", True),
        ("64:ff9b::808:808", True),
    ],
)
def test_public_addresses(address: str, public: bool) -> None:
    assert ytdlp_worker.is_public(address) == public


def test_a_name_that_leads_to_this_computer(tmp_path: Path) -> None:
    """The guard looks at the address of the connection, not at the name."""
    program = f"""
import importlib.util, socket, ssl, sys
spec = importlib.util.spec_from_file_location("w", {ytdlp_engine.WORKER.as_posix()!r})
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
listener = socket.create_server(("127.0.0.1", 0)); port = listener.getsockname()[1]
w.guard_connections()
def plain(): socket.create_connection(("localhost", port))
def secure(): ssl.create_default_context().wrap_socket(
    socket.socket(), server_hostname="localhost").connect(("localhost", port))
def quiet(): socket.socket().connect_ex(("127.0.0.1", port))
for attempt in (plain, secure, quiet):
    try: attempt()
    except w.NotPublic: print("refused")
w.guard_connections({{("127.0.0.1", port)}})
"""
    result = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)

    assert result.stdout.split() == ["refused"] * 3, result.stderr


class Website(http.server.SimpleHTTPRequestHandler):
    """On 127.0.0.1, which plays the internet, and on 127.0.0.2, which stays private."""

    requests: list[tuple[str, str]] = []
    folder = Path()

    def __init__(self, *args: object) -> None:
        super().__init__(*args, directory=str(self.folder))  # type: ignore[arg-type]

    def log_message(self, *args: object) -> None: ...

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        port = self.server.server_port  # type: ignore[attr-defined]
        host = str(self.server.server_address[0])
        self.requests.append((host, self.path))
        inside = f"http://127.0.0.2:{port}"
        pages = {
            "/one": '<video src="/clip.mp4"></video>',
            "/two": '<video src="/clip.mp4"></video><video src="/clip2.mp4"></video>',
            "/inside": f'<video src="{inside}/clip.mp4"></video>',
            "/youtube": '<iframe src="https://www.youtube.com/embed/good-video1"></iframe>',
            "/text": "<p>Only words</p>",
        }
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", f"{inside}/clip.mp4")
            self.end_headers()
        elif self.path in ("/login", "/busy"):
            self.send_error(401 if self.path == "/login" else 429)
        elif page := pages.get(self.path):
            body = f"<html><title>A page</title><body>{page}</body></html>".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.command == "HEAD":
            super().do_HEAD()
        else:
            super().do_GET()


class TestRealYtDlp:
    @pytest.fixture(autouse=True)
    def website(
        self, initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> Iterator[None]:
        script = Path(__file__).with_name("generic_ytdlp_worker.py")
        *flags, worker = ytdlp_engine._command()
        monkeypatch.setattr(ytdlp_engine, "_command", lambda: [*flags, str(script), worker])
        enable_youtube_import()

        folder = tmp_path / "site"
        folder.mkdir()
        make_video(folder / "clip.mp4", size="320x180", duration_s=4)
        monkeypatch.setattr(Website, "folder", folder)
        monkeypatch.setattr(Website, "requests", [])
        with (
            http.server.ThreadingHTTPServer(("127.0.0.1", 0), Website) as public,
            http.server.ThreadingHTTPServer(("127.0.0.2", public.server_port), Website) as private,
        ):
            for server in (public, private):
                threading.Thread(target=server.serve_forever, daemon=True).start()
            self.folder = folder
            self.base = f"http://127.0.0.1:{public.server_port}"
            self.inside = f"http://127.0.0.2:{public.server_port}"
            yield
            for server in (public, private):
                server.shutdown()

    def asked_inside(self) -> list[str]:
        return [path for host, path in Website.requests if host == "127.0.0.2"]

    async def look_up(self, path: str) -> Link:
        return links_store.save(await links._ask(Address(self.base + path)))

    async def fetch(self, path: str) -> Source:
        link = links_store.save(Link(self.base + path, title="x"))
        source = rights.source_for_link(link.id, "own")
        return await run_import(ImportRequest(source=source))

    @pytest.mark.parametrize("path", ["/clip.mp4", "/one"])
    async def test_from_a_link_to_a_file(self, path: str) -> None:
        link = await self.look_up(path)
        asked = len(Website.requests)
        assert link.title
        assert link.video_id is None

        result = await run_import(ImportRequest(source=rights.source_for_link(link.id, "own")))

        assert result.file_state == "present"
        assert (result.width, result.height) == (320, 180)
        assert asked <= 3

    async def test_a_stream_in_pieces_needs_no_other_program(self) -> None:
        run_ffmpeg(
            *("-i", str(self.folder / "clip.mp4"), "-c", "copy", "-hls_time", "1"),
            *("-hls_list_size", "0", str(self.folder / "stream.m3u8")),
        )

        result = await self.fetch("/stream.m3u8")

        assert result.file_state == "present"
        assert result.duration_s == pytest.approx(4, abs=0.5)

    @pytest.mark.parametrize(
        ("path", "expected"),
        [
            ("/redirect", "bad_link"),
            ("/inside", "bad_link"),
            ("/two", "link_is_playlist"),
            ("/youtube", "link_not_supported"),
            ("/text", "link_not_supported"),
            ("/login", "site_refused"),
            ("/busy", "site_refused"),
            ("/gone", "video_unavailable"),
        ],
    )
    async def test_refusals(self, path: str, expected: str) -> None:
        with pytest.raises((LinkError, ImportFailed)) as error:
            await self.look_up(path)
            await self.fetch(path)

        assert error.value.code == expected
        assert self.asked_inside() == []
        assert sum(asked == path for _, asked in Website.requests) <= 2

    async def test_an_address_inside_the_network(self) -> None:
        with pytest.raises(LinkError) as error:
            await links._ask(Address(f"{self.inside}/clip.mp4"))

        assert error.value.code == "bad_link"
        assert Website.requests == []

    async def test_a_stream_with_a_piece_inside_the_network(self) -> None:
        (self.folder / "stream.m3u8").write_text(
            "#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:4,\n"
            f"{self.inside}/piece.ts\n#EXT-X-ENDLIST\n"
        )

        with pytest.raises(ImportFailed) as error:
            await self.fetch("/stream.m3u8")

        assert error.value.code == "bad_link"
        assert self.asked_inside() == []

    @pytest.mark.parametrize("name", ["evil.mp4", "evil.webm", "evil.mkv"])
    async def test_a_video_that_is_really_a_playlist(self, name: str) -> None:
        """FFmpeg gets this file, and would follow the addresses in it."""
        (self.folder / name).write_text(
            "#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:4,\n"
            f"{self.inside}/piece.ts\n#EXT-X-ENDLIST\n"
        )

        with pytest.raises(ImportFailed):
            await self.fetch(f"/{name}")

        assert self.asked_inside() == []

    async def test_no_internet(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(LinkError) as error:
            await links._ask(Address("http://127.0.0.1:9/clip.mp4"))

        assert error.value.code == "offline"


def test_deno_gets_no_network() -> None:
    from yt_dlp.extractor.youtube.jsc._builtin import deno

    assert "--no-remote" in deno.DenoJCP._DENO_BASE_OPTIONS
    assert "--allow" not in Path(deno.__file__).read_text(encoding="utf-8")


class TestRules:
    """A new yt-dlp is only used when these rules still hold in it."""

    def problem(self, tmp_path: Path) -> str | None:
        program = f"""
import importlib.util, json
spec = importlib.util.spec_from_file_location("w", {ytdlp_engine.WORKER.as_posix()!r})
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
w.guard_connections()
{self.change}
print(json.dumps(w.website_problem({{"folder": {str(tmp_path)!r}, "ffmpeg_dir": "",
    "deno": {ytdlp_engine.find_deno_bin()!r}}})))
"""
        result = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    @pytest.mark.parametrize(
        ("change", "expected"),
        [
            ("", None),
            ("w.WEBSITES = ['default']; w.YOUTUBE_HOSTS = ()", "/embed"),
            ("w.restrict_website = lambda ydl: None", "/"),
            ("w.refuse_other_programs = lambda: None", "other programs"),
            ("w.is_public = lambda address: True", "private address"),
            ("w.ADULT_AGE = 99", "/adults"),
        ],
    )
    def test_notices_when_a_rule_is_gone(
        self, tmp_path: Path, change: str, expected: str | None
    ) -> None:
        self.change = change
        problem = self.problem(tmp_path)

        if expected is None:
            assert problem is None
        else:
            assert problem
            assert problem.startswith(expected)


def test_a_job_that_the_website_refuses_later(trendknip_home: Path, calls: Path) -> None:
    with make_client() as client:
        enable_youtube_import()
        link = check(client, f"{SITE}/late-refusal").json()
        source = choose(client, link["link_id"]).json()
        job = client.post("/api/jobs", json={"source_id": source["id"]}).json()
        for _ in range(200):
            job = client.get(f"/api/jobs/{job['id']}").json()
            if job["status"] == "failed":
                break
            threading.Event().wait(0.05)

    assert job["error_code"] == "site_refused"
    assert job["source"]["rights"]["basis"] == "own"


def test_job_stage_for_a_link(initialised_db: int) -> None:
    source = store.create_source(
        Source(id=new_id(), type="youtube", path="", url=f"{SITE}/x", file_state="pending")
    )
    store.create_job(Job(id=new_id(), source_id=source.id))

    with pytest.raises(rights.RightsError) as error:
        rights.check_start(source)

    assert error.value.code == "rights_required"
