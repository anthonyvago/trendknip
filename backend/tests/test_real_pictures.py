"""Realistic or drawn, what real pictures show, and video of an AI with an imitated service."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import FakeKeyring
from media_files import frame_at, make_video

from trendknip import config
from trendknip.create import ad_scenes, ads, assemble, facts
from trendknip.create.model import Creation, Options, Picture
from trendknip.create.pictures import ai_video, web
from trendknip.create.pictures.ai_video import AiVideo, prompt_for
from trendknip.create.pictures.base import Fetch, PictureError, Wish
from trendknip.create.pictures.card import short
from trendknip.create.pictures.person import without_names
from trendknip.create.pictures.stock import BRANDS, Clip, _fits, other_words, search_words
from trendknip.create.pictures.titles import colours_for, name_plate, title_card
from trendknip.create.stories import order_for, tell
from trendknip.create.understand import understand
from trendknip.pipeline import ffmpeg

AD = (
    'create an ad about my new company called "Social Media Kit", which is about teaching new '
    "Instagram users how to edit and capture their photos to make their photos more aesthetic."
)


@pytest.mark.parametrize(
    ("prompt", "style"),
    [
        (AD, "realistic"),
        ("An ad for my bakery De Gouden Korst in Utrecht, open from 7", "realistic"),
        ("Maak een reclame voor mijn fietsenwinkel Trapper in Gouda", "realistic"),
        ("Invitation for the opening of Studio Noor on 3 March", "realistic"),
        ("Reclame voor mijn winkel Dobbel met bordspellen en games", "realistic"),
        ("5 tips to sleep better", "realistic"),
        ("Leg uit hoe een zonnepaneel werkt", "realistic"),
        ("Three facts about the deep sea", "realistic"),
        ("Drie weetjes over Amsterdam", "realistic"),
        ("A realistic story about a firefighter", "realistic"),
        ("Een spannend verhaal met echte mensen", "realistic"),
        ("generate me 5 short videos based on Roblox stories", "drawn"),
        ("Maak een Roblox-filmpje van 20 seconden", "drawn"),
        ("Tips for Minecraft beginners", "drawn"),
        ("A cartoon about a shy dragon", "drawn"),
        ("Een tekenfilm over een verlegen draak", "drawn"),
        ("An animated ad for my bakery Crumb", "drawn"),
        ("Een getekend verhaal over de zee", "drawn"),
        ("A scary story about an empty hotel", ""),
        ("Een grappig verhaal over een kat", ""),
        ("A story about how to become brave", ""),
    ],
)
def test_the_style_of_a_prompt(prompt: str, style: str) -> None:
    assert understand(prompt).style == style


def test_every_trade_has_scenes_that_a_stock_can_find() -> None:
    assert len(ad_scenes.SEEN) == len(ads.TRADES)
    for seen in (*ad_scenes.SEEN, ad_scenes.ANY, ad_scenes.EVENT):
        wishes = list(vars(seen).values())
        assert len({search_words(wish) for wish in wishes}) == len(wishes)
        for wish in wishes:
            assert 2 <= len(search_words(wish).split()) <= 5, wish
            assert not set(wish.lower().split()) & BRANDS


def test_the_ad_of_the_owner_shows_people_with_phones() -> None:
    plan = understand(AD)
    story = tell(order_for(Creation(prompt=AD, plan=plan, options=Options()), 1))

    wishes = [scene.wish for scene in story.scenes]
    assert len(set(wishes)) == len(wishes)
    assert "hands editing photo on phone" in wishes or "woman takes photo with phone" in wishes
    assert all("sign" not in wish and "grey" not in wish for wish in wishes)
    titles = [scene.title for scene in story.scenes if scene.title]
    assert titles
    assert all(title.startswith("Social Media Kit") for title in titles)
    assert story.scenes[-1].title


def test_a_drawn_ad_keeps_its_sign() -> None:
    plan = understand(AD)
    plan.style = "drawn"
    story = tell(order_for(Creation(prompt=AD, plan=plan, options=Options()), 1))
    assert not any(scene.title for scene in story.scenes)


def test_every_trade_is_recognised_for_its_own_scenes() -> None:
    prompt = "An ad for my flower shop Roos in Delft"
    trade = ads.trade_of(prompt)
    assert facts.kind_of(prompt) == "ad"
    assert "florist" in ads.scenes_of(trade).work


def test_other_words_and_the_best_clip() -> None:
    assert other_words("woman takes photo with phone") == [
        "person takes picture smartphone",
        "woman takes photo",
    ]
    assert other_words("") == []

    def clip(page: str, portrait: bool = True) -> int:
        address = f"https://www.pexels.com/video/{page}-1/"
        return _fits(Clip("1", "", address, "", 9, portrait), "woman photo phone")

    assert clip("woman-taking-a-photo-with-her-phone") > clip("a-tree-in-the-wind")
    assert clip("woman-with-phone") > clip("woman-with-phone", portrait=False)
    assert clip("woman-with-phone") > clip("woman-with-phone-at-night")


def test_text_over_and_instead_of_a_picture(tmp_path: Path) -> None:
    colours = colours_for(3, None)
    plate = name_plate(["Social Media Kit", "socialmediakit.com"], colours[2], tmp_path / "a.png")
    card = title_card("A very long " * 30, colours, tmp_path / "b.png")
    odd = title_card("你好 \U0001f600", colours, tmp_path / "c.png")
    for file in (plate, card, odd):
        info = ffmpeg.probe(file, formats=("png_pipe",))
        assert (info.width, info.height) == (1080, 1920)
    assert short("You take twenty photos, and you do not like one of them at all.") == (
        "You take twenty photos"
    )

    video = make_video(tmp_path / "grey.mp4", duration_s=2)
    picture = Picture(source="pexels", ref="1", kind="video", file=str(video))
    plain = assemble.make_piece(picture, 45, tmp_path, number=0)
    named = assemble.make_piece(picture, 45, tmp_path, number=0, title=plate, warm=True)
    assert plain != named
    assert ffmpeg.probe(named).duration_s == pytest.approx(ffmpeg.probe(plain).duration_s)
    top = (slice(300, 560), slice(200, 880))
    assert abs(frame_at(named, 1.3)[top].astype(int) - frame_at(plain, 1.3)[top]).mean() > 8


# --------------------------------------------------------------------------
# Video of an AI
# --------------------------------------------------------------------------

KEY = "imitated-1234567890"
WISH = Wish("Woman takes photo with phone", "secret subject", 4, "secret words", 0, 0, 1, real=True)
HOST = "https://generativelanguage.googleapis.com"


class Google:
    def __init__(self, video: bytes) -> None:
        self.video = video
        self.asked: list[httpx.Request] = []
        self.inline = False
        self.states = ["PROCESSING", "ACTIVE"]
        self.special: Callable[[httpx.Request], httpx.Response | None] = lambda _: None

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if special := self.special(request):
            return special
        if request.url.host == "storage.googleapis.com":
            assert "x-goog-api-key" not in request.headers
            return httpx.Response(200, content=self.video)
        assert request.headers["x-goog-api-key"] == KEY
        if request.method == "POST":
            block: dict[str, Any] = {"type": "video", "mime_type": "video/mp4"}
            if self.inline:
                block["data"] = base64.b64encode(self.video).decode()
            else:
                block["uri"] = f"{HOST}/v1beta/files/abc123:download?alt=media"
            steps = [{"type": "thought"}, {"type": "model_output", "content": [block]}]
            return httpx.Response(200, json={"steps": steps})
        if request.url.path.endswith(":download"):
            return httpx.Response(302, headers={"location": "https://storage.googleapis.com/x.mp4"})
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        return httpx.Response(200, json={"state": state})

    @property
    def paid(self) -> int:
        return sum(request.method == "POST" for request in self.asked)


@pytest.fixture
def google(initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Google:
    fake = Google(make_video(tmp_path / "answer.mp4", duration_s=3).read_bytes())

    def client(timeout: httpx.Timeout = web.TIMEOUT) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(fake.answer), timeout=timeout)

    keyring = FakeKeyring()
    monkeypatch.setattr(web, "client", client)
    monkeypatch.setattr(config, "_keyring", lambda: keyring)
    monkeypatch.setattr(ai_video, "POLL_S", 0)
    return fake


def give_key() -> None:
    config.set_secret("gemini", KEY, config.DEFAULT_ADDRESSES["gemini"])


def found(wish: Wish = WISH) -> Picture:
    picture = AiVideo().find(wish, [])
    assert picture
    return picture


@pytest.mark.parametrize("inline", [True, False])
def test_a_video_is_paid_once(google: Google, tmp_path: Path, inline: bool) -> None:
    google.inline = inline
    give_key()
    source, to = AiVideo(), Fetch(tmp_path, "scene")
    picture = found()
    assert google.asked == [], "finding costs nothing"
    assert not source.is_bought(picture)

    file = source.fetch(picture, WISH, to)

    assert source.is_bought(picture)
    assert source.fetch(picture, WISH, to) == file
    assert google.paid == 1
    sent = json.loads(google.asked[0].content)
    assert sent["response_format"]["aspect_ratio"] == "9:16"
    assert sent["response_format"]["duration"] == "4s"
    assert "secret" not in google.asked[0].content.decode()


def test_a_paid_video_that_did_not_arrive_is_fetched_later(google: Google, tmp_path: Path) -> None:
    give_key()
    source, to, picture = AiVideo(), Fetch(tmp_path, "scene"), found()
    google.special = lambda r: httpx.Response(503) if r.method == "GET" else None
    with pytest.raises(PictureError) as error:
        source.fetch(picture, WISH, to)
    assert error.value.code == "ai_unreachable"
    assert source.is_bought(picture)

    google.special = lambda _: None
    assert source.fetch(picture, WISH, to).is_file()
    assert google.paid == 1


def test_what_it_costs(google: Google) -> None:
    source = AiVideo()
    assert source.estimate([WISH]) is None
    assert (source.state().ready, source.state().error_code) == (False, "ai_video_no_key")
    give_key()
    assert source.state().ready
    assert source.state().costs
    assert source.state().synthetic
    cost = source.estimate([WISH, replace(WISH, duration_s=1), replace(WISH, duration_s=40)])
    assert cost and cost.amount == pytest.approx((4 + 3 + 15) * 0.07)


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (httpx.Response(200, json={"steps": []}), "picture_refused"),
        (httpx.Response(400, json={"error": "blocked by safety"}), "picture_refused"),
        (httpx.Response(429, json={}), "ai_rate_limited"),
        (httpx.Response(403, json={}), "ai_bad_key"),
        (httpx.Response(404, json={}), "ai_model_missing"),
        (httpx.Response(500, json={}), "ai_unreachable"),
    ],
)
def test_a_refusal(google: Google, tmp_path: Path, answer: httpx.Response, code: str) -> None:
    give_key()
    google.special = lambda _: answer
    with pytest.raises(PictureError) as error:
        AiVideo().fetch(found(), WISH, Fetch(tmp_path, "scene"))
    assert error.value.code == code
    assert google.paid == 1, "asked again without a yes"


def test_an_address_elsewhere_gets_no_key(google: Google, tmp_path: Path) -> None:
    give_key()

    def elsewhere(request: httpx.Request) -> httpx.Response | None:
        assert request.url.host.endswith("googleapis.com")
        if request.url.path.endswith(":download"):
            return httpx.Response(302, headers={"location": "https://evil.example/x.mp4"})
        return None

    google.special = elsewhere
    with pytest.raises(PictureError) as error:
        AiVideo().fetch(found(), WISH, Fetch(tmp_path, "scene"))
    assert error.value.code == "picture_failed"


def test_nothing_unsuitable_is_asked(google: Google, tmp_path: Path) -> None:
    give_key()
    wish = replace(WISH, text="a naked child")
    with pytest.raises(PictureError) as error:
        AiVideo().fetch(found(wish), wish, Fetch(tmp_path, "scene"))
    assert error.value.code == "picture_refused"
    assert google.asked == []


def test_the_same_person_in_every_scene_and_no_names() -> None:
    first = prompt_for(WISH)
    second = prompt_for(replace(WISH, text="friends looking at phone", scene=3))
    other = prompt_for(replace(WISH, seed=2))

    def person(prompt: str) -> str:
        return prompt.split("it is ")[1].split(".")[0]

    assert person(first) == person(second) != person(other)
    assert "made-up adults" in first
    assert without_names("Taylor Swift dances with Tom Hanks in a park") == "dances with in a park"
    assert without_names("Woman takes photo. People smile") == "Woman takes photo. People smile"
    assert without_names("Elon Musk") == "an everyday scene"
