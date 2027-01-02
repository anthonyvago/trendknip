"""Realistic or drawn, what real pictures show, and video of an AI with an imitated service."""

from __future__ import annotations

from pathlib import Path

import pytest
from media_files import frame_at, make_video

from trendknip.create import ad_scenes, ads, assemble, facts
from trendknip.create.model import Creation, Options, Picture
from trendknip.create.pictures.card import short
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
