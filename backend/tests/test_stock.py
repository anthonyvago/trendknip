"""Pexels and Pixabay, with imitations of both."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import FakeKeyring
from media_files import make_video

from trendknip import config
from trendknip.create.model import Picture
from trendknip.create.pictures import stock, web
from trendknip.create.pictures.base import Fetch, PictureError, Wish
from trendknip.create.pictures.stock import Pexels, Pixabay, Stock, search_words
from trendknip.pipeline import ffmpeg

KEY = "stock-key-1234567890"
WISH = Wish(
    "A Roblox player walks through heavy rain in the city",
    "secret subject",
    2.0,
    "secret spoken text",
    video=0,
    scene=0,
    seed=1,
)


class Internet:
    """Answers like both websites, and writes down what was asked."""

    def __init__(self, video: bytes) -> None:
        self.video = video
        self.asked: list[httpx.Request] = []
        self.special: Callable[[httpx.Request], httpx.Response | None] = lambda _: None
        self.address = "https://{host}/files/{id}-{size}.mp4"

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if special := self.special(request):
            return special
        host = request.url.host
        if host == "api.pexels.com":
            assert request.headers["Authorization"] == KEY
            if request.url.path.startswith("/videos/videos/"):
                return httpx.Response(200, json=self.pexels(int(request.url.path.split("/")[-1])))
            return httpx.Response(200, json={"videos": [self.pexels(n) for n in (1, 2, 3)]})
        if host == "pixabay.com":
            assert request.url.params["key"] == KEY
            assert request.url.params["safesearch"] == "true"
            numbers = [int(request.url.params["id"])] if "id" in request.url.params else [1, 2, 3]
            return httpx.Response(200, json={"hits": [self.pixabay(n) for n in numbers]})
        assert host in ("videos.pexels.com", "cdn.pixabay.com")
        assert "Authorization" not in request.headers
        return httpx.Response(200, content=self.video)

    def file(self, host: str, number: int, size: str) -> str:
        return self.address.format(host=host, id=number, size=size)

    def pexels(self, number: int) -> dict[str, Any]:
        return {
            "id": number,
            "url": f"https://www.pexels.com/video/rain-{number}/",
            # The first one is too short.
            "duration": 1 if number == 1 else 12,
            "user": {"name": "Jane\u202e\nFilm"},
            "video_files": [
                {
                    "file_type": "video/mp4",
                    "width": w,
                    "height": h,
                    "link": self.file("videos.pexels.com", number, str(w)),
                }
                for w, h in ((540, 960), (2160, 3840), (1080, 1920))
            ],
        }

    def pixabay(self, number: int) -> dict[str, Any]:
        sizes = {"large": (3840, 2160), "small": (1280, 720)}
        return {
            "id": number,
            "pageURL": f"https://pixabay.com/videos/id-{number}/",
            "duration": 1 if number == 1 else 12,
            "user": "Jane Film",
            "videos": {
                name: {
                    "url": self.file("cdn.pixabay.com", number, str(w)),
                    "width": w,
                    "height": h,
                }
                for name, (w, h) in sizes.items()
            },
        }


@pytest.fixture
def internet(initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Internet:
    video = make_video(tmp_path / "stock.mp4", size="180x320", duration_s=3).read_bytes()
    fake = Internet(video)

    def client(timeout: httpx.Timeout = web.TIMEOUT) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(fake.answer), timeout=timeout)

    monkeypatch.setattr(web, "client", client)
    monkeypatch.setattr(config, "_keyring", lambda keyring=FakeKeyring(): keyring)  # noqa: B008
    for source in (Pexels, Pixabay):
        config.set_secret(source.secret, KEY, config.DEFAULT_ADDRESSES[source.secret])
    return fake


BOTH = pytest.mark.parametrize("source", [Pexels(), Pixabay()], ids=["pexels", "pixabay"])


def test_only_some_words_go_out() -> None:
    assert search_words(WISH.text) == "walks through heavy rain city"
    assert search_words("A Minecraft character") == ""


@BOTH
def test_find_and_fetch(internet: Internet, source: Stock, tmp_path: Path) -> None:
    first = source.find(WISH, [])
    assert first is not None
    second = source.find(replace(WISH, scene=1), [first])
    assert second is not None
    third = source.find(replace(WISH, scene=2), [first, second])

    assert (first.ref, second.ref, third) == ("2", "3", None)
    assert first.credit.startswith(f"Jane Film / {source.name}: https://")
    assert len(internet.asked) == 1, "an answer has to be kept for a day"

    file = source.fetch(first, WISH, Fetch(tmp_path, "scene"))
    again = source.fetch(first, WISH, Fetch(tmp_path, "other"))

    assert file == again
    assert ffmpeg.probe(file).has_video
    assert len(internet.asked) == 2, "one copy for all videos"
    # Large enough for the whole height, and not larger than needed.
    assert internet.asked[1].url.path.endswith("1080.mp4" if source.id == "pexels" else "3840.mp4")
    for request in internet.asked:
        assert "secret" not in str(request.url)


@BOTH
def test_a_picture_from_a_day_ago(internet: Internet, source: Stock, tmp_path: Path) -> None:
    """The kept answer and the file have gone, so the website is asked for this one."""
    picture = Picture(source=source.id, ref="3", kind="video")

    assert source.fetch(picture, WISH, Fetch(tmp_path, "scene")).is_file()


@BOTH
@pytest.mark.parametrize(
    "address",
    [
        "http://{host}/{id}-{size}.mp4",
        "https://{host}.evil.example/{id}-{size}.mp4",
        "https://{host}@127.0.0.1/{id}-{size}.mp4",
        "https://{host}:8443/{id}-{size}.mp4",
        "file:///etc/passwd?{host}{id}{size}",
    ],
)
def test_files_from_elsewhere(internet: Internet, source: Stock, address: str) -> None:
    internet.address = address

    assert source.find(WISH, []) is None


@BOTH
@pytest.mark.parametrize(
    ("status", "code", "final"),
    [(401, "stock_key_invalid", True), (429, "stock_limit", True), (500, "picture_failed", False),
     (302, "picture_failed", False)],
)  # fmt: skip
def test_refusals(internet: Internet, source: Stock, status: int, code: str, final: bool) -> None:
    internet.special = lambda _: httpx.Response(
        status, headers={"Location": "http://127.0.0.1/"}, text="no"
    )

    with pytest.raises(PictureError) as error:
        source.find(WISH, [])

    assert (error.value.code, error.value.final) == (code, final)
    assert len(internet.asked) == 1


def test_pixabay_says_400_to_a_wrong_key(internet: Internet) -> None:
    internet.special = lambda _: httpx.Response(400, text="[ERROR 400] Invalid or missing API key")

    with pytest.raises(PictureError) as error:
        Pixabay().find(WISH, [])

    assert error.value.code == "stock_key_invalid"


@BOTH
def test_no_network_tells_no_key(
    internet: Internet, source: Stock, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"no route to {request.url}")

    internet.special = fail

    with caplog.at_level("DEBUG"), pytest.raises(PictureError) as error:
        source.find(WISH, [])

    assert error.value.code == "offline"
    assert KEY not in caplog.text
    assert KEY not in repr(error.value) + repr(error.value.__cause__)


@BOTH
@pytest.mark.parametrize(
    "answer",
    [
        *("[]", "{}", '{"videos": 5, "hits": 5}', "no json", "null"),
        '{"videos": [{"id": "../x"}], "hits": [null, {"id": []}]}',
    ],
)
def test_strange_answers(internet: Internet, source: Stock, answer: str) -> None:
    internet.special = lambda _: httpx.Response(200, text=answer)

    if answer == "no json":
        with pytest.raises(PictureError):
            source.find(WISH, [])
    else:
        assert source.find(WISH, []) is None


@BOTH
def test_a_file_that_is_no_video(internet: Internet, source: Stock, tmp_path: Path) -> None:
    internet.video = b"#EXTM3U\n#EXTINF:10,\nfile:///etc/passwd\n"

    with pytest.raises(PictureError) as error:
        source.fetch(
            Picture(source=source.id, ref="2", kind="video"), WISH, Fetch(tmp_path, "scene")
        )

    assert error.value.code == "picture_failed"
    assert not list(stock.folder().glob("*.mp4"))


@BOTH
def test_too_large_and_cancelled(
    internet: Internet, source: Stock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    picture = Picture(source=source.id, ref="2", kind="video")
    with pytest.raises(ffmpeg.Cancelled):
        source.fetch(picture, WISH, Fetch(tmp_path, "scene", cancelled=lambda: True))
    monkeypatch.setattr(web, "MAX_FILE", 1000)
    with pytest.raises(PictureError):
        source.fetch(picture, WISH, Fetch(tmp_path, "scene"))

    assert [file.name for file in stock.folder().iterdir()] == ["answers"]


@BOTH
def test_without_a_key(internet: Internet, source: Stock) -> None:
    assert source.state().ready
    config.delete_secret(source.secret)

    assert source.state().error_code == "stock_no_key"
    with pytest.raises(PictureError) as error:
        source.find(WISH, [])
    assert (error.value.code, error.value.final) == ("stock_no_key", True)


@BOTH
def test_a_reference_that_is_a_path(internet: Internet, source: Stock, tmp_path: Path) -> None:
    with pytest.raises(PictureError):
        source.fetch(
            Picture(source=source.id, ref="../../x", kind="video"), WISH, Fetch(tmp_path, "scene")
        )


def test_clean_up(trendknip_home: Path) -> None:
    folder = stock.folder()
    (folder / "answers").mkdir(parents=True)
    now = time.time()
    for name, age in (
        ("old.mp4", 31),
        ("new.mp4", 1),
        ("answers/old.json", 2),
        ("answers/new.json", 0),
    ):
        (folder / name).write_text(json.dumps({}))
        os.utime(folder / name, (now - age * 86400, now - age * 86400))

    stock.clean_up()

    left = sorted(f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file())
    assert left == ["answers/new.json", "new.mp4"]
