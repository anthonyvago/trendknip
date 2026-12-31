"""Captions that keep out of the areas that apps cover."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from trendknip.db.models import Clip, ClipEdit
from trendknip.jobs.exports import fingerprint
from trendknip.pipeline import captions, safe_area
from trendknip.pipeline.captions import PRESETS, CaptionStyle, captions_area
from trendknip.pipeline.reframe import _usual
from trendknip.pipeline.reframe.croppath import CropPath
from trendknip.pipeline.transcript import Word

UPRIGHT = (1080, 1920)
CASES = json.loads((Path(__file__).parent / "data" / "safe_area.json").read_text("utf-8"))
TEXTS = [
    "Niemand vertelt je dat verantwoordelijkheid nemen zo duur is.",
    "Ja.",
    "In 2019 had ik arbeidsongeschiktheidsverzekeringen en nul klanten, echt waar.",
]


def say(text: str) -> list[Word]:
    return [Word(word, index * 0.4, index * 0.4 + 0.4) for index, word in enumerate(text.split())]


def own(style: CaptionStyle) -> CaptionStyle:
    return style.model_copy(update={"id": "user-0a1b2c3d", "builtin": False})


@pytest.mark.parametrize("style", PRESETS.values(), ids=PRESETS)
@pytest.mark.parametrize("text", TEXTS)
def test_every_style_stays_in_the_free_area(style: CaptionStyle, text: str) -> None:
    placed = safe_area.clear_style(style, say(text), frame=UPRIGHT)

    area = captions_area(say(text), placed, frame=UPRIGHT, position=None)

    assert area is not None
    assert area.y >= 0.15 * 1920
    assert area.y + area.height <= 0.65 * 1920
    assert area.x >= 0.18 * 1080
    assert area.x + area.width <= 0.82 * 1080


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_goes_above_a_face_that_is_in_the_way(case: dict) -> None:
    assert safe_area.above_face(*case["captions"], tuple(case["faces"])) == pytest.approx(
        case["up"]
    )


def test_leaves_the_face_free_unless_a_title_is_there() -> None:
    style, words = PRESETS["bold_pop"], say(TEXTS[0])
    placed = safe_area.clear_style(style, words, frame=UPRIGHT, faces=(0.4, 0.7))
    area = captions_area(words, placed, frame=UPRIGHT, position=None)

    assert area is not None
    assert area.y >= 0.15 * 1920
    assert area.y + area.height <= 0.4 * 1920
    titled = safe_area.clear_style(style, words, frame=UPRIGHT, faces=(0.4, 0.7), title=True)
    assert titled.position == safe_area.clear_style(style, words, frame=UPRIGHT).position


def test_own_styles_and_other_shapes_stay_as_they_are() -> None:
    style = PRESETS["bold_pop"]

    assert safe_area.clear_style(own(style), say("Ja"), frame=UPRIGHT) == own(style)
    for frame in ((1080, 1080), (1920, 1080)):
        assert safe_area.clear_style(style, say("Ja"), frame=frame) is style


def test_the_side_margin_is_not_part_of_a_saved_style() -> None:
    placed = safe_area.clear_style(PRESETS["boxed"], say("Ja"), frame=UPRIGHT)

    assert placed.side_margin > captions.SIDE_MARGIN
    assert "side_margin" not in placed.model_dump(mode="json")


def test_old_clips_and_their_exports_stay_the_same() -> None:
    old = Clip("c", "j", 0, 5, clear_captions=False)
    edit = ClipEdit("c")

    def marks(style: CaptionStyle, ratio: str) -> int:
        choice = replace(edit, ratio=ratio)
        clips = (old, replace(old, clear_captions=True))
        return len({fingerprint(clip, choice, style, -14) for clip in clips})

    assert marks(PRESETS["bold_pop"], "9:16") == 2
    assert marks(PRESETS["bold_pop"], "1:1") == 1
    assert marks(own(PRESETS["bold_pop"]), "9:16") == 1


def test_the_height_of_faces_is_kept_with_the_framing(tmp_path: Path) -> None:
    low = np.array([[0.2] * 95 + [0.8] * 5, [0.5] * 95 + [1.4] * 5])
    assert _usual([low]) == (0.2, 0.5)
    assert _usual([]) is None
    assert _usual([np.empty((2, 0))]) is None

    path = CropPath(1920, 1080, faces=(0.2, 0.5))
    assert CropPath.load(path.save(tmp_path / "path.json")) == path
    # Made by an older version.
    assert CropPath.from_dict({"source_width": 2, "source_height": 2}).faces is None
