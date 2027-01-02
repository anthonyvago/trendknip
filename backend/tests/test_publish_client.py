"""The Postiz client and the search for its address, over real HTTP."""

from __future__ import annotations

import logging
import socket
import threading
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fake_postiz import KEY, FakePostiz
from publish_fixtures import use_server, write_video

from trendknip import config
from trendknip.publish import address, connection
from trendknip.publish import client as client_module
from trendknip.publish.client import Media, PostizClient, to_html
from trendknip.publish.errors import PublishError


def _code(pasted: str) -> str:
    with pytest.raises(PublishError) as error:
        address.candidates(pasted)
    return error.value.code


class TestAddress:
    @pytest.mark.parametrize(
        "pasted",
        [
            "postiz.example.com",
            "https://postiz.example.com/",
            " https://postiz.example.com/api ",
            "https://postiz.example.com/api/public/v1/",
            "https://postiz.example.com/launches",
        ],
    )
    def test_finds_the_usual_address_of_an_own_server(self, pasted: str) -> None:
        assert "https://postiz.example.com/api/public/v1" in address.candidates(pasted)

    def test_a_separate_backend_address_is_tried_too(self) -> None:
        assert "https://api.example.com/public/v1" in address.candidates("api.example.com")

    def test_a_full_address_ending_in_api_comes_first(self) -> None:
        found = address.candidates("https://example.com/postiz/api")

        assert found[0] == "https://example.com/postiz/api/public/v1"

    def test_the_internet_needs_https(self) -> None:
        assert _code("http://postiz.example.com") == "https_required"
        assert _code("http://8.8.8.8:5000") == "https_required"
        assert all(url.startswith("https://") for url in address.candidates("postiz.example.com"))

    @pytest.mark.parametrize(
        "host",
        ["localhost:4007", "127.0.0.1:4007", "192.168.1.20", "nas", "nas.local", "[::1]:4007"],
    )
    def test_the_local_network_may_use_http(self, host: str) -> None:
        assert f"http://{host}/api/public/v1" in address.candidates(f"http://{host}")
        assert f"https://{host}/api/public/v1" in address.candidates(host)

    @pytest.mark.parametrize(
        "host",
        ["127.1", "010.8.8.8", "134744072", "0x08080808", "0x8.8.8.8", "8.8.8.0x8", "134744072."],
    )
    def test_refuses_addresses_in_disguise(self, host: str) -> None:
        assert _code(f"http://{host}") == "bad_address"
        assert _code(f"https://{host}/api") == "bad_address"

    @pytest.mark.parametrize(
        "host",
        [
            "[::ffff:8.8.8.8]",
            "[2002:808:808::1]",  # 6to4 of 8.8.8.8
            "[2001:0:808:808::1]",  # Teredo
            "[64:ff9b::808:808]",  # NAT64
            "[2001:4860:4860::8888]",
            "8.8.8.8.",
            "nas.local.example.com",
            "ⓝas",
        ],
    )
    def test_what_leads_to_the_internet_is_not_private(self, host: str) -> None:
        assert _code(f"http://{host}") in ("https_required", "bad_address")

    @pytest.mark.parametrize("host", ["[::ffff:192.168.1.2]", "[fe80::1]", "[fd00::1]", "nas."])
    def test_other_forms_of_private_addresses(self, host: str) -> None:
        assert address.candidates(f"http://{host}")

    @pytest.mark.parametrize(
        "pasted", ["", "   ", "ftp://example.com", "https://me:pw@example.com", "a b", "http://[x"]
    )
    def test_refuses_what_is_not_an_address(self, pasted: str) -> None:
        assert _code(pasted) == "bad_address"


class TestConnection:
    @pytest.mark.parametrize("path", ["", "/", "/api", "/api/public/v1", "/launches"])
    def test_finds_the_api(self, fake_postiz: FakePostiz, path: str) -> None:
        use_server(fake_postiz.address + path)

        connection.test()

    def test_finds_an_api_without_a_prefix(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.prefix = "/public/v1"

        connection.test()

    def test_without_a_scheme_nothing_is_sent_in_the_clear(self, fake_postiz: FakePostiz) -> None:
        use_server(fake_postiz.address.removeprefix("http://"))

        assert _test_code() == "unreachable"
        assert fake_postiz.requests == 0

    def test_another_website_is_a_bad_address(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.prefix = "/something/else"

        assert _test_code() == "bad_address"

    def test_a_refused_key(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.key = "another"

        assert _test_code() == "key_invalid"

    def test_a_server_that_speaks_of_a_subscription(self, fake_postiz: FakePostiz) -> None:
        body = {"msg": "No subscription found"}
        fake_postiz.answer("GET /is-connected", 401, body, phase="received")

        assert _test_code() == "key_invalid"

    def test_a_server_that_is_off(self, fake_postiz: FakePostiz) -> None:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            use_server(f"http://127.0.0.1:{free.getsockname()[1]}")

        assert _test_code() == "unreachable"

    def test_without_a_key(self, fake_postiz: FakePostiz) -> None:
        config.delete_secret("postiz_api_key")

        assert _test_code() == "key_missing"


def _test_code() -> str:
    with pytest.raises(PublishError) as error:
        connection.test()
    return error.value.code


class TestKey:
    def test_is_sent_without_bearer(self, fake_postiz: FakePostiz) -> None:
        PostizClient(fake_postiz.url, f" Bearer {KEY}\n").check()

    @pytest.mark.parametrize("key", ["geheim\nX-Evil: 1", "geheimé", "ge heim", ""])
    def test_an_unusable_key_is_refused_without_repeating_it(self, key: str) -> None:
        with pytest.raises(PublishError) as error:
            PostizClient("http://127.0.0.1:1", key)

        assert error.value.code == "key_invalid"
        assert "geheim" not in str(error.value)

    def test_never_appears_in_errors_or_logs(
        self, fake_postiz: FakePostiz, caplog: pytest.LogCaptureFixture
    ) -> None:
        caplog.set_level(logging.DEBUG)
        fake_postiz.cut("GET /integrations", "received")
        fake_postiz.answer("GET /integrations", 500, {"message": "boom"}, phase="received")

        client = PostizClient(fake_postiz.url, KEY)
        client.check()
        for _ in range(2):
            with pytest.raises(PublishError) as error:
                client.channels()
            chain = f"{error.value!r} {error.value.__cause__!r} {error.value.message}"
            assert KEY not in chain
        with pytest.raises(PublishError):
            PostizClient(fake_postiz.url, "wrong-key").check()

        assert KEY not in caplog.text
        assert "wrong-key" not in caplog.text

    def test_does_not_pass_a_proxy_on_the_way_to_a_private_address(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for name in ("NO_PROXY", "no_proxy"):
            monkeypatch.delenv(name, raising=False)
        with FakePostiz() as proxy:
            for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
                monkeypatch.setenv(name, proxy.address)

            PostizClient(fake_postiz.url, KEY).check()

            assert proxy.requests == 0


class TestAnswers:
    def test_a_server_that_drips(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(client_module, "_DEADLINE_S", 0.5)
        fake_postiz.trickle("GET /integrations")
        started = time.monotonic()

        with pytest.raises(PublishError) as error:
            PostizClient(fake_postiz.url, KEY).channels()

        assert (error.value.code, error.value.uncertain) == ("unreachable", True)
        assert time.monotonic() - started < 3

    def test_an_endless_answer(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(client_module, "_LARGEST_ANSWER", 100)

        with pytest.raises(PublishError, match="too large"):
            PostizClient(fake_postiz.url, KEY).channels()

    @pytest.mark.parametrize(
        ("value", "seconds"),
        [("30", 30), ("99999", 3600), ("9" * 5000, None), ("٣٠", None), ("-1", None), (None, None)],
    )
    def test_waiting_time(self, value: str | None, seconds: int | None) -> None:
        assert client_module._seconds(value) == seconds


def test_finding_and_testing_at_the_same_time(fake_postiz: FakePostiz) -> None:
    """``test`` forgets the address while others look it up."""

    def work(index: int) -> None:
        if index % 2:
            connection.test()
        else:
            connection.connect().channels()

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, range(40)))


class TestUpload:
    def test_streams_a_large_file_with_progress(self, tmp_path: Path) -> None:
        size = 200 * 1024**2
        file = tmp_path / "clip.mp4"
        write_video(file, size)
        steps: list[float] = []

        with _Sink() as sink:
            tracemalloc.start()
            media = PostizClient(sink.url, KEY).upload(file, steps.append)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

        assert media.id == "m1"
        assert sink.received > size
        assert steps == sorted(steps)
        assert steps[-1] == 1
        assert len(steps) > 100
        assert peak < 20 * 1024**2

    def test_a_file_over_the_limit_is_not_sent(
        self, fake_postiz: FakePostiz, tmp_path: Path
    ) -> None:
        file = tmp_path / "clip.mp4"
        write_video(file, 1024**3 + 1)

        with pytest.raises(PublishError, match="1 GB"):
            PostizClient(fake_postiz.url, KEY).upload(file, lambda _: None)

        assert fake_postiz.count("POST /upload") == 0


class _Sink:
    """Accepts an upload of any size without keeping it."""

    def __enter__(self) -> _Sink:
        sink = self
        sink.received = 0

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def do_POST(self) -> None:  # noqa: N802
                left = int(self.headers["Content-Length"])
                while left:
                    left -= len(chunk := self.rfile.read(min(left, 65536)))
                    sink.received += len(chunk)
                self.send_response(201)
                self.end_headers()
                self.wfile.write(b'{"id": "m1", "path": "https://x.test/m1.mp4"}')

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.mark.parametrize(
    ("status", "body", "code", "uncertain"),
    [
        (400, {"message": "post is too long"}, "postiz_refused", False),
        (402, {"message": "Upgrade"}, "postiz_refused", False),
        (413, {}, "file_too_large", False),
        (429, {"message": "ThrottlerException"}, "rate_limited", False),
        (404, {}, "bad_address", False),
        (500, {"message": "Internal"}, "postiz_error", True),
        (502, {}, "postiz_error", True),
    ],
)
def test_refusals_of_a_new_post(
    fake_postiz: FakePostiz, status: int, body: dict, code: str, uncertain: bool
) -> None:
    fake_postiz.answer("POST /posts", status, body, phase="received")

    with pytest.raises(PublishError) as error:
        PostizClient(fake_postiz.url, KEY).create_post(
            mode="draft",
            date=datetime.now(UTC),
            integration_id="ch-linkedin",
            content="x",
            media=Media(id="m", path="p"),
            settings={},
        )

    assert (error.value.code, error.value.uncertain) == (code, uncertain)


def test_a_redirect_is_not_followed(fake_postiz: FakePostiz) -> None:
    fake_postiz.answer("GET /is-connected", 302, {}, phase="received")

    with pytest.raises(PublishError) as error:
        PostizClient(fake_postiz.url, KEY).check()

    assert error.value.code == "bad_address"


def test_text_becomes_html_paragraphs() -> None:
    assert to_html("A & B <3\r\n\r\nC") == "<p>A &amp; B &lt;3</p><p></p><p>C</p>"
