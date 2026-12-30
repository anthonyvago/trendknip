"""The Postiz client and the search for its address, over real HTTP."""

from __future__ import annotations

import logging
import socket
import threading
import tracemalloc
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fake_postiz import KEY, FakePostiz
from publish_fixtures import use_server, write_video

from trendknip import config
from trendknip.publish import address, connection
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
        assert f"http://{host}/api/public/v1" in address.candidates(host)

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

    def test_works_without_a_scheme(self, fake_postiz: FakePostiz) -> None:
        use_server(fake_postiz.address.removeprefix("http://"))

        connection.test()

    def test_another_website_is_a_bad_address(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.prefix = "/something/else"

        assert _test_code() == "bad_address"

    def test_a_refused_key(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.key = "another"

        assert _test_code() == "key_invalid"

    def test_no_subscription(self, fake_postiz: FakePostiz) -> None:
        body = {"msg": "No subscription found"}
        fake_postiz.answer("GET /is-connected", 401, body, phase="received")

        assert _test_code() == "no_subscription"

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
        with PostizClient(fake_postiz.url, f" Bearer {KEY}\n") as client:
            client.check()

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

        with PostizClient(fake_postiz.url, KEY) as client:
            client.check()
            for _ in range(2):
                with pytest.raises(PublishError) as error:
                    client.channels()
                chain = f"{error.value!r} {error.value.__cause__!r} {error.value.message}"
                assert KEY not in chain
        with pytest.raises(PublishError), PostizClient(fake_postiz.url, "wrong-key") as client:
            client.check()

        assert KEY not in caplog.text
        assert "wrong-key" not in caplog.text


class TestUpload:
    def test_streams_a_large_file_with_progress(self, tmp_path: Path) -> None:
        size = 200 * 1024**2
        file = tmp_path / "clip.mp4"
        write_video(file, size)
        steps: list[float] = []

        with _Sink() as sink, PostizClient(sink.url, KEY) as client:
            tracemalloc.start()
            media = client.upload(file, steps.append)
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

        with (
            PostizClient(fake_postiz.url, KEY) as client,
            pytest.raises(PublishError, match="1 GB"),
        ):
            client.upload(file, lambda _: None)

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
        (402, {"message": "Upgrade"}, "plan_limit", False),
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

    with PostizClient(fake_postiz.url, KEY) as client, pytest.raises(PublishError) as error:
        client.create_post(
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

    with PostizClient(fake_postiz.url, KEY) as client, pytest.raises(PublishError) as error:
        client.check()

    assert error.value.code == "bad_address"


def test_text_becomes_html_paragraphs() -> None:
    assert to_html("A & B <3\r\n\r\nC") == "<p>A &amp; B &lt;3</p><p></p><p>C</p>"
