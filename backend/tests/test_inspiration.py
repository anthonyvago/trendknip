"""Examples that become a look: measuring, reading, asking an AI, and keeping."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fake_http import FakeService, Reply, Request, serve
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import make_video, run_ffmpeg

from trendknip import config, paths
from trendknip.create.inspiration import captions, finding, frames, reader, sight, words
from trendknip.create.inspiration.measure import measure
from trendknip.create.look import Character, Look
from trendknip.create.model import Creation, Options, Plan
from trendknip.create.pictures.base import Fetch, Wish
from trendknip.create.pictures.drawn import Drawn
from trendknip.db import connection, creation_store
from trendknip.importers import ytdlp_engine, ytdlp_worker
from trendknip.providers.base import BadAnswer

BLUE, SAND, RED, GREEN = (70, 140, 220), (225, 195, 130), (220, 40, 45), (40, 150, 70)
H, W = 180, 240


def scene(sky=BLUE, ground=SAND, thing=RED, at: int = 100, noise: int = 6) -> np.ndarray:
    """A sky, a ground, and something in a clear colour."""
    picture = np.zeros((H, W, 3), np.int16)
    picture[:100], picture[100:] = sky, ground
    picture[80:125, at : at + 25] = thing
    picture += np.random.default_rng(at).integers(-noise, noise + 1, picture.shape, dtype=np.int16)
    return picture.clip(0, 255).astype(np.uint8)


def near(colour: np.ndarray, wanted: tuple[int, int, int]) -> bool:
    return bool(np.abs(colour * 255 - np.array(wanted)).max() < 30)


def has(colours: list[np.ndarray], wanted: tuple[int, int, int]) -> bool:
    return any(near(colour, wanted) for colour in colours)


class TestMeasure:
    def test_every_colour_has_its_place(self) -> None:
        found = measure([scene()])
        assert near(found.sky, BLUE)
        assert near(found.ground, SAND)
        assert has(found.accents, RED)

    @pytest.mark.parametrize("page", [(0, 0, 0), (255, 255, 255)])
    def test_bars_and_the_page_around_a_screenshot_do_not_count(self, page) -> None:
        around = np.full((H * 2, W * 2, 3), page, np.uint8)
        around[H // 2 : H // 2 + H, W // 2 : W // 2 + W] = scene()
        found, plain = measure([around]), measure([scene()])
        assert near(found.sky, BLUE)
        assert near(found.ground, SAND)
        assert abs(found.brightness - plain.brightness) < 0.05

    def test_buttons_and_watermarks_do_not_count(self) -> None:
        skies = [BLUE, (200, 220, 240), (120, 170, 230), (30, 60, 140)]
        pictures = [scene(skies[i % 4], at=i * 17, ground=(200 - i * 12,) * 3) for i in range(12)]
        clean = measure(pictures)
        for picture in pictures:
            picture[8:20, 180:230] = (255, 0, 255)
            picture[8:20:3, 180:230] = 0
        found = measure(pictures)
        assert not has(found.accents, (255, 0, 255))
        assert near(found.sky, tuple((clean.sky * 255).astype(int)))

    def test_titles_between_the_scenes_do_not_count(self) -> None:
        title = np.full((H, W, 3), 255, np.uint8)
        assert near(measure([title, title, scene(), title]).sky, BLUE)

    def test_black_and_white(self) -> None:
        shades = np.tile(np.linspace(20, 230, W).astype(np.uint8)[None, :, None], (H, 1, 3))
        found = measure([shades])
        assert found.colourful < 0.05
        assert found.accents

    @pytest.mark.parametrize("shade", [0, 128, 255])
    def test_one_colour(self, shade: int) -> None:
        found = measure([np.full((H, W, 3), shade, np.uint8)])
        made, _ = finding.combine([finding.from_pictures(found, shot_s=None, captions=None)])
        assert made.palette.accents

    def test_day_evening_and_night(self) -> None:
        def light(*colours: Any) -> str | None:
            found = measure([scene(*colours)])
            return finding.from_pictures(found, shot_s=None, captions=None).light

        assert light() == "day"
        assert light((240, 140, 60), (150, 80, 40), (90, 40, 30)) == "evening"
        assert light((12, 16, 40), (20, 24, 30), (200, 180, 90)) == "night"


class TestCaptions:
    def with_text(self, row: float | None) -> list[np.ndarray]:
        pictures = []
        for index in range(8):
            picture = scene(at=index * 20).repeat(2, axis=0).repeat(2, axis=1)
            if row is not None:
                top = int(row * len(picture)) - 9
                left = 120 + index * 3
                picture[top - 4 : top + 22, left - 8 : left + 240] = 10
                for letter in range(24):
                    picture[top : top + 18, left + letter * 10 : left + letter * 10 + 4] = 250
            pictures.append(picture)
        return pictures

    @pytest.mark.parametrize(("row", "place"), [(0.2, "top"), (0.5, "middle"), (0.8, "bottom")])
    def test_place(self, row: float, place: str) -> None:
        assert captions.place(self.with_text(row)) == place

    def test_no_text(self) -> None:
        assert captions.place(self.with_text(None)) is None


class TestWords:
    def test_both_languages(self) -> None:
        assert finding.from_text("Een eng verhaal in een donker bos in de regen").model_dump(
            exclude_defaults=True
        ) == {
            "places": ["forest"],
            "light": "night",
            "weather": "rain",
            "mood": "tense",
            "tone": "scary",
        }
        assert finding.from_text("A sunny island").places == ["sea"]

    def test_short_words_have_to_be_complete(self) -> None:
        assert words.most("English bosses drain the seating", words.PLACES) == []
        assert words.most("English", words.TONES) == []

    def test_nothing_of_the_text_is_kept(self) -> None:
        assert "Secret" not in finding.from_text("Secret plan in the city").model_dump_json()


ANSWER = {
    "places": ["street", "moon", "street"],
    "light": "night",
    "weather": "rain",
    "mood": "tense",
    "tone": "epic",
    "camera_height": "low",
    "camera_distance": "far",
    "figures": [
        {"head": "hood", "hair": "black", "skin": "dark", "face": "plain", "jacket": "red"}
        | {"trousers": "sky", "shoes": "white", "backpack": "none"}
    ],
    "words": 'Mario Kart runs through wet "Neon City" streets. Second sentence.',
}


class TestSight:
    def test_only_words_from_the_lists(self) -> None:
        seen = sight.read(ANSWER)
        assert (seen.places, seen.light, seen.height) == (["street"], "night", "low")
        (figure,) = seen.figures
        assert (figure.head, figure.jacket, figure.bag) == ("hood", sight.COLOURS["red"], None)
        assert figure.trousers == Character().trousers

    def test_names_do_not_get_through(self) -> None:
        text = 'A fast Mario Kart race through wet "Neon City" streets. Second sentence.'
        assert sight.without_names(text) == "A fast race through wet streets"

    @pytest.mark.parametrize("answer", [[], {}, {"places": "street"}, {"places": [["street"]]}])
    def test_useless_answers(self, answer: Any) -> None:
        with pytest.raises(BadAnswer):
            sight.read(answer)

    def test_strange_values_do_no_harm(self) -> None:
        seen = sight.read({"light": "day", "places": 3, "figures": [None, {"head": ["x"]}]})
        assert seen.figures[0].head == Character().head


class TestCombine:
    def test_the_first_example_counts_most(self) -> None:
        one = finding.Finding(palette=finding.DEFAULT, light="night", places=["sea"], shot_s=2)
        two = finding.Finding(light="day", places=["town", "sea"], shot_s=4, tone="epic")
        made, _ = finding.combine([one, two])
        assert (made.light, made.places, made.shot_s) == ("night", ["sea", "town"], 3)
        assert made.tone == "epic"
        assert made.camera.pace > 1

    def test_nothing_known(self) -> None:
        made, characters = finding.combine([])
        assert made.palette == finding.DEFAULT
        assert characters == []


# --------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Three shots of two seconds."""
    file = tmp_path_factory.mktemp("example") / "example.mp4"
    colours = ("0x468cdc", "0xdc282d", "0x289646")
    inputs = [
        part
        for c in colours
        for part in ("-f", "lavfi", "-i", f"color={c}:size=640x360:rate=25:duration=2")
    ]
    run_ffmpeg(
        *inputs,
        *("-filter_complex", "[0][1][2]concat=n=3,noise=alls=12:allf=t[v]", "-map", "[v]"),
        *("-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(file)),
    )
    return file


@pytest.fixture(scope="module")
def picture(tmp_path_factory: pytest.TempPathFactory) -> Path:
    file = tmp_path_factory.mktemp("example") / "shot.png"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc2=size=800x600", "-frames:v", "1", str(file))
    return file


def test_a_video_is_only_looked_at(video: Path) -> None:
    seen = frames.open_video(video)
    assert len(seen.pictures) == 12
    assert max(seen.pictures[0].shape) == frames.SHOWN_SIDE
    assert seen.shot_s == pytest.approx(2, abs=0.1)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with make_client() as client:
        yield client


def wait_for(client: TestClient, item: dict[str, Any]) -> dict[str, Any]:
    for _ in range(600):
        item = client.get(f"/api/create/inspiration/{item['id']}").json()
        if item["status"] != "reading":
            return item
        time.sleep(0.05)
    raise AssertionError("The example is still being read.")


def add(client: TestClient, **example: Any) -> dict[str, Any]:
    answer = client.post("/api/create/inspiration", json=example)
    assert answer.status_code == 201, answer.text
    return wait_for(client, answer.json())


def error_of(answer: Any) -> str:
    return answer.json()["detail"]["code"]


class TestFiles:
    def test_from_a_video_to_a_look(self, client: TestClient, video: Path) -> None:
        item = add(client, path=str(video))
        assert (item["status"], item["kind"], item["name"]) == ("ready", "video", "example.mp4")
        assert item["seen_by_ai"] is False
        shown = client.get(item["thumbnails"][0])
        assert shown.content[:2] == b"\xff\xd8"
        made = client.post("/api/create/look", json={"inspirations": [item["id"]]}).json()
        assert Look.model_validate(made["look"]).shot_s == 2

        assert client.delete(f"/api/create/inspiration/{item['id']}").status_code == 204
        assert not reader.folder_of(item["id"]).exists()
        assert client.get(f"/api/create/inspiration/{item['id']}").status_code == 404
        assert video.exists()

    def test_a_pasted_screenshot(self, client: TestClient, picture: Path) -> None:
        answer = client.post(
            "/api/create/inspiration/upload",
            files={"file": ("..\\image.png", picture.read_bytes())},
        )
        item = wait_for(client, answer.json())
        assert (item["status"], item["kind"], item["name"]) == ("ready", "picture", "image.png")
        assert not list(paths.media_dir().glob("incoming-*"))

    def test_texts(self, client: TestClient, tmp_path: Path) -> None:
        note = tmp_path / "idea.txt"
        note.write_text("A spooky castle at night, in the snow")
        ids = [add(client, path=str(note))["id"], add(client, text="A happy boat race")["id"]]
        made = client.post("/api/create/look", json={"inspirations": ids}).json()["look"]
        assert (made["light"], made["weather"], made["places"]) == ("night", "snow", ["sea"])

    @pytest.mark.parametrize(
        ("name", "content", "code"),
        [
            ("a.mp4", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n", "unreadable_media"),
            ("a.png", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n", "unreadable_picture"),
            ("a.jpg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", "unreadable_picture"),
            ("a.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 40, "unreadable_picture"),
            ("a.txt", b"\0\1\2", "unreadable_text"),
            ("a.txt", b"x" * 300_000, "unreadable_text"),
        ],
    )
    def test_hostile_files(
        self, client: TestClient, tmp_path: Path, name: str, content: bytes, code: str
    ) -> None:
        (tmp_path / name).write_bytes(content)
        item = add(client, path=str(tmp_path / name))
        assert (item["status"], item["error_code"]) == ("failed", code)

    def test_a_picture_that_would_fill_the_memory(self, client: TestClient, tmp_path: Path) -> None:
        file = tmp_path / "large.png"
        run_ffmpeg("-f", "lavfi", "-i", "color=red:size=9000x6000", "-frames:v", "1", str(file))
        assert file.stat().st_size < 1_000_000
        assert add(client, path=str(file))["error_code"] == "picture_too_large"

    def test_sound_only(self, client: TestClient, tmp_path: Path) -> None:
        file = tmp_path / "sound.mp4"
        run_ffmpeg("-f", "lavfi", "-i", "sine", "-t", "1", str(file))
        assert add(client, path=str(file))["error_code"] == "no_picture"

    @pytest.mark.parametrize(
        ("example", "status", "code"),
        [
            ({"path": "/nowhere/a.mp4"}, 404, "file_missing"),
            ({"path": "relative.mp4"}, 404, "file_missing"),
            ({"path": __file__}, 422, "unsupported_example"),
            ({"text": "  "}, 422, "unreadable_text"),
            ({"url": "http://127.0.0.1/x"}, 422, None),
            ({"url": "file:///etc/passwd"}, 422, None),
        ],
    )
    def test_refused_at_once(self, client: TestClient, example, status: int, code) -> None:
        answer = client.post("/api/create/inspiration", json=example)
        assert answer.status_code == status
        assert code is None or error_of(answer) == code

    def test_unused_ones_go(self, client: TestClient) -> None:
        used, unused, fresh = (add(client, text=f"the sea {i}")["id"] for i in range(3))
        creation_store.add(
            Creation(
                prompt="x", plan=Plan(subject="x", count=1), options=Options(inspirations=[used])
            )
        )
        with connection() as conn:
            conn.execute(
                "UPDATE inspirations SET created_at = '2026-01-01T00:00:00+00:00' WHERE id != ?",
                (fresh,),
            )
        lost = reader.folder_of("0123456789abcdef")
        lost.mkdir(parents=True)

        reader.clean_up()

        addresses = [f"/api/create/inspiration/{item_id}" for item_id in (used, unused, fresh)]
        left = [client.get(address).status_code for address in addresses]
        assert left == [200, 404, 200]
        assert not lost.exists()
        assert timedelta(hours=12) < reader.KEEP_UNUSED


def likeness(one: np.ndarray, other: np.ndarray) -> float:
    """1 for the same picture, whatever its size, light, or contrast, and about 0 for another."""

    def small(picture: np.ndarray) -> np.ndarray:
        rows = np.linspace(0, len(picture) - 1, 64).astype(int)
        columns = np.linspace(0, picture.shape[1] - 1, 36).astype(int)
        grey = picture[rows][:, columns].mean(axis=2)
        return (grey - grey.mean()) / (grey.std() + 1e-6)

    return float((small(one) * small(other)).mean())


def test_no_picture_of_the_example_gets_into_the_video(client: TestClient, tmp_path: Path) -> None:
    example = make_video(tmp_path / "example.mp4", size="720x1280", duration_s=2)
    item = add(client, path=str(example))
    shown = frames.open_video(example).pictures
    made = client.post("/api/create/look", json={"inspirations": [item["id"]]}).json()
    # The look is all that goes on. Nothing of the example can be needed any more.
    example.unlink()
    client.delete(f"/api/create/inspiration/{item['id']}")

    wish = Wish(
        "a boy walks home",
        "a story",
        0.4,
        "He walked.",
        video=0,
        scene=0,
        seed=7,
        look=Look.model_validate(made["look"]),
    )
    source = Drawn()
    drawn = source.find(wish, [])
    assert drawn
    result = frames.open_video(source.fetch(drawn, wish, Fetch(tmp_path, "scene"))).pictures

    assert likeness(shown[0], shown[0][::2, ::2] // 2 + 60) > 0.9, "this would not notice a copy"
    assert max(likeness(a, b) for a in shown for b in result) < 0.5


# --------------------------------------------------------------------------
# An AI that can see
# --------------------------------------------------------------------------


def ollama(capabilities: list[str], content: str = json.dumps(ANSWER)) -> Any:
    def answer(request: Request) -> Reply:
        if request.path == "/api/show":
            return Reply(body={"capabilities": capabilities})
        message = {"role": "assistant", "content": content}
        return Reply(body={"message": message, "done": True, "done_reason": "stop"})

    return serve(answer)


def use_ollama(service: FakeService) -> None:
    settings = config.load()
    settings.active_provider = "ollama"
    settings.provider("ollama").base_url = service.url
    settings.provider("ollama").model = "gemma3:4b"
    config.save(settings)


class TestAI:
    def test_it_sees_one_picture(self, client: TestClient, video: Path) -> None:
        with ollama(["completion", "vision"]) as service:
            use_ollama(service)
            item = add(client, path=str(video))
            asked = [r for r in service.requests if r.path == "/api/chat"]
        assert item["seen_by_ai"] is True
        assert len(asked) == 1
        assert len(asked[0].body["messages"][1]["images"]) == 1
        made = client.post("/api/create/look", json={"inspirations": [item["id"]]}).json()
        assert made["look"]["places"] == ["street"]
        assert made["characters"][0]["head"] == "hood"

    @pytest.mark.parametrize(
        ("capabilities", "content"), [(["completion"], "{}"), (["vision"], "no idea")]
    )
    def test_without_a_usable_answer_the_colours_stay(
        self, client: TestClient, video: Path, capabilities: list[str], content: str
    ) -> None:
        with ollama(capabilities, content) as service:
            use_ollama(service)
            item = add(client, path=str(video))
        assert (item["status"], item["seen_by_ai"]) == ("ready", False)

    def test_pictures_have_their_own_notice(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with ollama(["vision"]) as service:
            use_ollama(service)
            # As if it runs on another computer, and the user agreed to text.
            monkeypatch.setattr("trendknip.providers.is_this_computer", lambda _: False)
            settings = config.load()
            server = settings.receiver("ollama")
            assert server
            settings.general.ai_notice_accepted = [server]
            config.save(settings)

            refused = client.post("/api/create/inspiration", json={"path": str(video)})
            assert refused.status_code == 409
            assert refused.json()["detail"]["about"] == "pictures"
            assert not [r for r in service.requests if r.path == "/api/chat"]

            item = add(client, path=str(video), pictures_to_ai=False)
            assert item["seen_by_ai"] is False
            assert not [r for r in service.requests if r.path == "/api/chat"]

            settings.general.ai_pictures_accepted = [server]
            config.save(settings)
            assert add(client, path=str(video))["seen_by_ai"] is True


# --------------------------------------------------------------------------
# Links
# --------------------------------------------------------------------------


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch, picture: Path) -> Iterator[FakeService]:
    """A page behind the real worker, for which the test server is the internet."""
    page = (
        "<html><head><title>x</title><meta property='og:title' content='Racing &amp; more'>"
        "<meta property=og:description content='A sunny island'>"
        "<meta property='og:image' content='/shot'></head><body>"
    )

    def answer(request: Request) -> Reply:
        if request.path == "/shot":
            return Reply(body=picture.read_bytes())
        if request.path == "/bare":
            return Reply(body=iter([b"<p>nothing"]), headers={"Content-Type": "text/html"})
        if request.path == "/inside":
            return Reply(302, b"", {"Location": "http://10.0.0.1/"})
        if request.path == "/tube":
            return Reply(302, b"", {"Location": "http://www.youtube.com/watch?v=x"})
        if request.path == "/page":
            return Reply(body=iter([page.encode()]), headers={"Content-Type": "text/html"})
        return Reply(403, b"")

    script = Path(__file__).with_name("generic_ytdlp_worker.py")
    monkeypatch.setattr(
        ytdlp_engine, "_command", lambda: [sys.executable, str(script), ytdlp_worker.__file__]
    )
    with serve(answer) as service:
        yield service


def read_page(web: FakeService, path: str) -> reader._Read:
    return asyncio.run(reader._read_page(web.url + path))


class TestLinks:
    def test_what_a_page_offers_for_a_preview(self, initialised_db: int, web: FakeService) -> None:
        read = read_page(web, "/page")
        assert (read.name, read.limited) == ("Racing & more", True)
        assert (read.finding.places, read.finding.light) == (["sea"], "day")
        assert read.finding.palette
        assert [request.path for request in web.requests] == ["/page", "/shot"]
        assert not list(paths.work_dir().glob("*"))

    @pytest.mark.parametrize(
        ("path", "code"),
        [
            ("/bare", "link_no_preview"),
            ("/refused", "site_refused"),
            ("/inside", "bad_link"),
            ("/tube", "link_not_supported"),
        ],
    )
    def test_refused(self, initialised_db: int, web: FakeService, path: str, code: str) -> None:
        with pytest.raises(Exception) as caught:  # noqa: PT011
            read_page(web, path)
        assert getattr(caught.value, "code", None) == code

    def test_youtube_is_never_fetched(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async def fail(*_: Any, **__: Any) -> None:
            raise AssertionError("Nothing may be fetched.")

        monkeypatch.setattr(reader, "run_worker", fail)
        item = add(client, url="https://www.youtube.com/shorts/aqz-KE-bpKQ")
        assert (item["status"], item["limited"], item["thumbnails"]) == ("ready", True, [])
        assert "aqz-KE-bpKQ" in item["embed_url"]
        assert client.get(item["embed_url"]).status_code == 200


# --------------------------------------------------------------------------
# My looks and my characters
# --------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["looks", "characters"])
def test_saved_ones(client: TestClient, kind: str) -> None:
    address = f"/api/create/{kind}"
    content = (
        Look(palette=finding.DEFAULT, name="Mine") if kind == "looks" else Character(name="Mine")
    ).model_dump(mode="json")
    saved = client.post(address, json=content).json()
    assert saved["name"] == "Mine"
    changed = client.put(f"{address}/{saved['id']}", json=saved | {"name": "Other"}).json()
    assert client.get(address).json() == [changed]
    assert client.put(f"{address}/unknown", json=saved).status_code == 404
    assert client.post(address, json=content | {"secret": 1}).status_code == 422
    assert client.delete(f"{address}/{saved['id']}").status_code == 204
    assert client.get(address).json() == []


def test_a_figure(client: TestClient) -> None:
    answer = client.post("/api/create/figure", json=Character().model_dump(mode="json"))
    assert answer.content[:4] == b"\x89PNG"


def test_every_example_is_private(video: Path) -> None:
    with make_client(authenticated=False) as client:
        assert client.get("/api/create/looks").status_code == 401
        assert client.get("/media/inspiration/0123456789abcdef/0").status_code in (401, 403)
