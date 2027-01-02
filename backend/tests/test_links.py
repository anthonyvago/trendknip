"""A pasted link: the address, the answer, and what yt-dlp may not do on the way.

The real yt-dlp only meets servers on this computer. Nothing here uses the internet.
"""

from __future__ import annotations

import contextlib
import http.server
import json
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client
from media_files import make_audio, make_video, run_ffmpeg

from trendknip import app as app_module
from trendknip import disk, links, paths, rights
from trendknip.api import links as links_api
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
        ("http://creativecommons.org/licenses/by/3.0/nl/", "CC BY"),
        ("https://creativecommons.org/licenses/by/4.0/deed.en", "CC BY"),
        ("Creative Commons Attribution 4.0 International", "CC BY"),
        ("Creative Commons Attribution 3.0", "CC BY"),
        ("CC BY 4.0", "CC BY"),
        ("by", "CC BY"),
        ("Creative Commons Attribution-ShareAlike 3.0", "CC BY-SA"),
        ("Creative Commons Attribution-Share Alike 4.0", "CC BY-SA"),
        ("https://creativecommons.org/licenses/by-sa/4.0/", "CC BY-SA"),
        ("CC-BY-SA 4.0", "CC BY-SA"),
        ("by-sa", "CC BY-SA"),
        ("https://creativecommons.org/publicdomain/zero/1.0/", "CC0"),
        ("CC0", "CC0"),
        ("CC0 1.0 Universal", "CC0"),
        # Not for clips that can earn money, in every way we met.
        *((text, None) for text in ("by-nc", "by-nd", "CC BY-NC-SA 4.0", "CC BY-NC 4.0 NL")),
        ("Creative Commons Attribution-NonCommercial", None),
        ("Creative Commons Attribution - Non-Commercial 4.0", None),
        ("Creative Commons Attribution, not for commercial use", None),
        ("Creative Commons Attribution, no derivative works", None),
        ("https://creativecommons.org/licenses/by-nc-nd/4.0/", None),
        ("https://creativecommons.org.evil.example/licenses/by/4.0/", None),
        ("Not licensed under Creative Commons Attribution", None),
        ("CC BY 4.0, except for the music", None),
        ("CC BY or CC BY-NC", None),
        ("Standard YouTube License", None),
        ("Written by me", None),
        ("Creative Commons", None),
        ("", None),
        (None, None),
        (5, None),
    ],
)
def test_licence(text: object, name: str | None) -> None:
    assert ytdlp_worker.licence_name(text) == name


@pytest.mark.parametrize(
    ("info", "maker"),
    [
        ({"uploader": "someone@example.com", "creator": "Jane Film"}, "Jane Film"),
        ({"uploader": "Uploader", "creators": ["Jane Film", "John"]}, "Jane Film"),
        ({"uploader": "Uploader", "artist": "Jane Film"}, "Jane Film"),
        ({"uploader": "someone@example.com"}, None),
        ({"uploader": "Uploader", "channel": "Channel"}, "Channel"),
        ({"uploader": " ", "creator": 5}, None),
    ],
)
def test_maker(info: dict[str, object], maker: str | None) -> None:
    assert ytdlp_worker.maker_of(info, {"website": True}) == maker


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
            "credit": None,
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
        assert (answer["title"], answer["license"]) == ("From the feed", "CC BY")
        assert answer["estimated_bytes"] == 300_000_000

    @pytest.mark.parametrize(
        ("url", "status", "expected"),
        [
            ("nonsense", 422, "bad_link"),
            (f"{SITE}/refused", 422, "site_refused"),
            (f"{SITE}/unsupported", 422, "link_not_supported"),
            (f"{SITE}/gone", 422, "video_unavailable"),
            (f"{SITE}/silent", 422, "no_audio"),
            (f"{SITE}/unreachable", 503, "site_unreachable"),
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

    def test_unknown_length_and_size(self, client: TestClient) -> None:
        link = check(client, f"{SITE}/unknown-size").json()
        source = choose(client, link["link_id"]).json()
        estimate = client.get(f"/api/sources/{source['id']}/import-estimate").json()

        for answer in (link, estimate):
            assert (answer["duration_s"], answer["estimated_bytes"]) == (None, None)
        assert estimate["needs_confirmation"] is False

    def test_long_and_strange_texts(self, client: TestClient) -> None:
        link = check(client, f"{SITE}/long-title").json()

        assert len(link["title"]) == links.MAX_TEXT
        assert links._text("a\u202egnp.exe\u2066 b") == "a gnp.exe b"

    async def test_cancelling_stops_the_lookup(self, client: TestClient) -> None:
        class Browser:
            def __init__(self, gone: bool) -> None:
                self.gone = gone

            async def is_disconnected(self) -> bool:
                return self.gone

        async def look_up(page: str, *, gone: bool):
            return await links_api.check_link(links_api.LinkIn(url=f"{SITE}/{page}"), Browser(gone))

        begin = time.monotonic()
        cancelled = await look_up("slow", gone=True)
        again = await look_up("interview", gone=False)

        assert cancelled.status_code == 499
        assert again.title == "Interview about old clocks"
        assert time.monotonic() - begin < 8
        assert not ytdlp_engine.looking_up.locked()

    def test_leaves_youtube_alone_after_a_refusal(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[str] = []

        async def refuse(_action: str, _folder: Path, *, url: str, **_: object) -> None:
            asked.append(url)
            raise ytdlp_engine.WorkerError("youtube_refused", "not a bot")

        with monkeypatch.context() as patch:
            patch.setattr(links, "run_worker", refuse)
            assert code(check(client, WATCH)) == "youtube_refused"
            paused = check(client, WATCH)
            assert (paused.status_code, code(paused)) == (409, "youtube_paused")
            assert paused.json()["detail"]["paused_until"]
        assert asked == [WATCH]
        # Another website has nothing to do with it, and what the feed knows needs no question.
        assert check(client, f"{SITE}/interview").status_code == 200
        add_feed_video(VIDEO)
        assert check(client, WATCH).status_code == 200
        assert not ytdlp_engine.looking_up.locked()

    def test_one_at_a_time_and_not_during_an_update(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with ytdlp_engine.looking_up:
            busy = check(client, f"{SITE}/interview")
            update = client.post("/api/updates/ytdlp", json={"action": "update"})

            monkeypatch.setattr(ytdlp, "is_working", lambda: True)
            updating = check(client, f"{SITE}/interview")

        assert (busy.status_code, code(busy)) == (409, "link_busy")
        assert (updating.status_code, code(updating)) == (409, "busy")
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
        assert link["license"] == "CC BY-SA"

        source = choose(client, link["link_id"], "creative_commons").json()

        assert source["rights"]["attribution"] == link["credit"]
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
        *((address, False) for address in ("fec0::1", "::127.0.0.1", "::ffff:0:127.0.0.1")),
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
            "/titled": f'<h1>x</h1><video src="/clip.mp4"></video>{"<p>word</p>" * 10}',
            "/formats": '<video><source src="/large.ogv"><source src="/clip.mp4"></video>',
            "/huge-page": "<p>word</p>" * 3_000_000,
        }
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", f"{inside}/clip.mp4")
            self.end_headers()
        elif self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/clip.mp4")
            self.end_headers()
        elif self.path == "/slow":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            for _ in range(100):
                self.wfile.write(b"<p>")
                self.wfile.flush()
                time.sleep(0.2)
        elif self.path == "/endless.mp4":
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.end_headers()
            with contextlib.suppress(OSError):
                while True:
                    self.wfile.write(bytes(100_000))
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

    @pytest.mark.parametrize(
        ("name", "codecs"),
        [
            ("old.webm", ("libvpx", "libvorbis")),
            ("old.ogv", ("libtheora", "libvorbis")),
            ("old.flv", ("flv", "aac")),
            ("old.avi", ("wmv2", "libmp3lame")),
        ],
    )
    async def test_a_codec_that_does_not_fit_in_mp4(
        self, name: str, codecs: tuple[str, str]
    ) -> None:
        picture, sound = codecs
        run_ffmpeg(
            *("-i", str(self.folder / "clip.mp4"), "-c:v", picture, "-c:a", sound),
            *("-ar", "44100", str(self.folder / name)),
        )

        result = await self.fetch(f"/{name}")

        assert (result.file_state, result.width) == ("present", 320)

    async def test_mp4_comes_before_an_unknown_kind_of_video(self) -> None:
        make_video(self.folder / "large.mp4", size="640x360", duration_s=4)
        run_ffmpeg(
            *("-i", str(self.folder / "large.mp4"), "-c:v", "libtheora", "-c:a", "libvorbis"),
            str(self.folder / "large.ogv"),
        )

        result = await self.fetch("/formats")

        assert Path(result.path).suffix == ".mp4"
        assert not any(path == "/large.ogv" for _, path in Website.requests)

    def test_archives_offer_an_unknown_kind_next_to_mp4(self) -> None:
        formats = [
            {"format_id": "1", "ext": "mp4", "height": 360},
            {"format_id": "2", "ext": "ogv", "height": 480},
            {"format_id": "3", "ext": "mp3", "vcodec": "none"},
        ]
        known = [item | {"vcodec": "vp9"} for item in formats[:2]]

        assert [f["format_id"] for f in ytdlp_worker.usable_formats(formats)] == ["1", "3"]
        assert ytdlp_worker.usable_formats(formats[1:]) == formats[1:]
        assert ytdlp_worker.usable_formats(known) == known

    async def test_sound_without_picture(self) -> None:
        make_audio(self.folder / "talk.mp3")

        result = await self.fetch("/talk.mp3")

        assert (result.has_video, result.has_audio) == (False, True)

    async def test_picture_without_sound(self) -> None:
        run_ffmpeg("-i", str(self.folder / "clip.mp4"), "-an", str(self.folder / "silent.mp4"))

        with pytest.raises(ImportFailed) as error:
            await self.fetch("/silent.mp4")

        assert error.value.code == "no_audio"

    @pytest.mark.parametrize(("free", "code"), [(10**12, "confirm_large"), (10**8, "disk_full")])
    async def test_a_size_nobody_tells_is_guarded(
        self, monkeypatch: pytest.MonkeyPatch, free: int, code: str
    ) -> None:
        monkeypatch.setattr(rights, "LARGE_BYTES", 5_000_000)
        monkeypatch.setenv("TEST_FREE_BYTES", str(free))

        with pytest.raises(ImportFailed) as error:
            await self.fetch("/endless.mp4")

        assert error.value.code == code
        if code == "confirm_large":
            source = rights_store.find_by_url(f"{self.base}/endless.mp4")
            estimate = rights.estimate_source(source)
            assert estimate.needs_confirmation
            assert estimate.estimated_bytes > 5_000_000

    async def test_a_redirect_keeps_the_pasted_address(self) -> None:
        assert (await self.look_up("/moved")).url == f"{self.base}/moved"

        answer = await ytdlp_engine.run_worker(
            "look_up", self.folder, url=f"{self.base}/moved", website=True, video_id=None
        )
        # This is the address after the redirect, or nothing.
        assert answer["url"] is None

    async def test_the_title_is_that_of_the_page(self) -> None:
        assert (await self.look_up("/titled")).title == "A page"

    async def test_a_page_that_never_ends(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(LinkError) as error:
            await self.look_up("/huge-page")
        assert error.value.code == "link_not_supported"

        monkeypatch.setattr(ytdlp_engine, "DETAILS_TIMEOUT_S", 3)
        begin = time.monotonic()
        with pytest.raises(ImportFailed):
            await self.fetch("/slow")
        assert time.monotonic() - begin < 10

    async def test_a_name_that_does_not_exist(self) -> None:
        with pytest.raises(LinkError) as error:
            await links._ask(Address("https://name-that-does-not-exist.invalid/a.mp4"))

        assert error.value.code in ("site_unreachable", "offline")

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

    async def test_nobody_answers(self) -> None:
        with pytest.raises(LinkError) as error:
            await links._ask(Address("http://127.0.0.1:9/clip.mp4"))

        assert error.value.code == "site_unreachable"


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


@pytest.mark.parametrize(
    ("page", "basis", "expected"),
    [
        ("late-refusal", "own", "site_refused"),
        ("license-changed", "creative_commons", "license_changed"),
        ("unknown-size", "own", "confirm_large"),
    ],
)
def test_a_job_that_stops_at_the_download(
    trendknip_home: Path,
    calls: Path,
    page: str,
    basis: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The downloader runs in a process of its own and still sees the real disk.
    monkeypatch.setattr(disk, "free", lambda *_, **__: 10**12)
    with make_client() as client:
        enable_youtube_import()
        link = check(client, f"{SITE}/{page}").json()
        source = choose(client, link["link_id"], basis).json()
        job = client.post("/api/jobs", json={"source_id": source["id"]}).json()
        for _ in range(200):
            job = client.get(f"/api/jobs/{job['id']}").json()
            if job["status"] == "failed":
                break
            threading.Event().wait(0.05)

        if expected == "confirm_large":
            refused = client.post("/api/jobs", json={"source_id": source["id"]})
            assert code(refused) == "confirm_large"
            assert refused.json()["detail"]["estimated_bytes"] == 6 * 10**9

    assert job["error_code"] == expected
    assert job["source"]["rights"]["basis"] == basis


def test_job_stage_for_a_link(initialised_db: int) -> None:
    source = store.create_source(
        Source(id=new_id(), type="youtube", path="", url=f"{SITE}/x", file_state="pending")
    )
    store.create_job(Job(id=new_id(), source_id=source.id))

    with pytest.raises(rights.RightsError) as error:
        rights.check_start(source)

    assert error.value.code == "rights_required"
