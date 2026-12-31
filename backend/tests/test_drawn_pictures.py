"""Pictures the app draws itself (SPECIFICATION.md, 8.8)."""

from __future__ import annotations

import itertools
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import get_args

import numpy as np
import pytest
import skia

from trendknip.create.look import Camera, Character, Face, Head, Look, Palette
from trendknip.create.model import Picture
from trendknip.create.pictures import drawn
from trendknip.create.pictures.base import Fetch, PictureError, Wish
from trendknip.create.pictures.drawing.choice import NAMES, mood_of
from trendknip.create.pictures.drawing.details import Details
from trendknip.create.pictures.drawing.painter import Page, make_setting
from trendknip.create.pictures.drawing.portrait import portrait
from trendknip.create.pictures.drawing.settings import SETTINGS
from trendknip.create.pictures.drawn import Drawn
from trendknip.pipeline import ffmpeg

WISH = Wish("a dark corridor", "stories", 1.0, "He was scared.", video=0, scene=0, seed=7)


def picture(
    name: str, t: float = 1.0, *, seed: int = 7, mood: str = "calm", details: Details | None = None
) -> np.ndarray:
    request = {
        "setting": name,
        "variant": "0",
        "details": asdict(details or Details()),
        "mood": mood,
        "duration_s": 4.0,
        "seed": seed,
        "scene": 0,
    }
    return Page().paint(make_setting(request), t).copy()


def difference(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a.astype(int) - b.astype(int))[..., :3].mean())


def test_the_names_are_the_same_on_both_sides() -> None:
    assert set(NAMES) == set(SETTINGS)


@pytest.mark.parametrize("name", NAMES)
def test_every_setting_moves_and_differs_per_video(name: str) -> None:
    first = picture(name)

    assert first[..., :3].std() > 10, "an empty picture"
    assert (first[..., 3] == 255).all(), "transparent"
    assert np.array_equal(first, picture(name)), "not the same again"
    assert difference(first, picture(name, 2.0)) > 0.5, "stands still"
    assert difference(first, picture(name, seed=8)) > 5, "the same in every video"
    assert difference(first, picture(name, mood="tense")) > 5, "the mood does nothing"


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("a player at his computer", "room"),
        ("an obby high in the sky", "course"),
        ("a long dark hallway in a school", "corridor"),
        ("two friends talking", "talk"),
        ("a golden key", "thing"),
        ("a small boat on the ocean", "sea"),
        ("a village seen from above", "town"),
    ],
)
def test_the_picture_follows_the_wish(text: str, name: str) -> None:
    found = Drawn().find(replace(WISH, text=text, spoken=""), [])

    assert found is not None
    assert found.ref == f"{name}#0"


def test_a_video_of_the_same_words_does_not_repeat_itself() -> None:
    used: list[Picture] = []
    for scene in range(20):
        found = Drawn().find(replace(WISH, scene=scene), used)
        assert found is not None
        used.append(found)

    refs = [p.ref for p in used]
    assert len(set(refs)) == len(refs)
    names = [ref.partition("#")[0] for ref in refs]
    assert all(len(set(names[i : i + 5])) == 5 for i in range(16))


@pytest.mark.parametrize(
    ("spoken", "mood"),
    [
        ("He was so scared that he screamed.", "tense"),
        ("Niemand kende het geheim.", "mysterious"),
        ("Ze moest huilen van verdriet.", "sad"),
    ],
)
def test_mood(spoken: str, mood: str) -> None:
    assert mood_of(replace(WISH, text="", spoken=spoken)) == mood


def test_the_file(tmp_path: Path) -> None:
    source = Drawn()
    steps: list[float] = []
    found = source.find(WISH, [])
    assert found is not None

    file = source.fetch(found, WISH, Fetch(tmp_path, "scene", steps.append))

    info = ffmpeg.probe(file)
    assert (info.width, info.height, info.fps) == (1080, 1920, 30)
    assert (info.matrix, info.has_audio) == ("bt709", False)
    assert info.duration_s >= WISH.duration_s
    assert steps == sorted(steps)
    assert steps[-1] == 1.0
    assert [f.name for f in tmp_path.iterdir()] == ["scene.mp4"]


def test_red_stays_red(tmp_path: Path) -> None:
    """The memory of the painter and ffmpeg could disagree about the order of the colours."""
    heart = Wish("a heart", "", 1.0, "", video=0, scene=0, seed=7)
    file = Drawn().fetch(
        Picture(source="drawn", ref="thing#0", kind="video"), heart, Fetch(tmp_path, "scene")
    )

    _, frame = next(ffmpeg.read_frames(file, start_s=0.95, end_s=1, fps=30, width=108, height=192))
    red, green, blue = frame[60:110, 35:75].reshape(-1, 3).astype(int).T
    assert ((red > 130) & (green < 90) & (blue < 120)).mean() > 0.1


def test_cancelling_leaves_nothing(tmp_path: Path) -> None:
    with pytest.raises(ffmpeg.Cancelled):
        Drawn().fetch(
            Picture(source="drawn", ref="map#0", kind="video"),
            replace(WISH, duration_s=60),
            Fetch(tmp_path, "scene", cancelled=lambda: True),
        )

    assert list(tmp_path.iterdir()) == []


def test_an_unknown_name(tmp_path: Path) -> None:
    unknown = Picture(source="drawn", ref="../x#0", kind="video")

    with pytest.raises(PictureError):
        Drawn().fetch(unknown, WISH, Fetch(tmp_path, "scene"))


LOOK = Look(
    palette=Palette(
        sky="#2b1055", horizon="#ff7eb3", ground="#3d2c8d", light="#ffd580", accents=["#00f5d4"]
    ),
    light="night",
    mood="tense",
    places=["sea", "town"],
    camera=Camera(height="high", distance="far", pace=1.5),
)


def test_a_look_decides_what_the_story_leaves_open() -> None:
    plain = replace(WISH, text="", spoken="", look=LOOK)
    first = Drawn().find(plain, [])
    second = Drawn().find(replace(plain, scene=1), [first] if first else [])
    asked = Drawn().find(replace(plain, text="a computer in a bedroom"), [])

    assert [p.ref for p in (first, second, asked) if p] == ["sea#0", "town#0", "room#0"]
    assert mood_of(plain) == "tense"


@pytest.mark.parametrize("name", NAMES)
def test_every_setting_takes_a_look_and_characters(name: str) -> None:
    who = Character(head="curly", face="glasses", jacket="#ff0000").model_dump()
    request = {"setting": name, "variant": "0", "mood": "tense", "duration_s": 4.0, "seed": 7}
    request |= {"scene": 0, "details": asdict(Details()), "look": LOOK.model_dump(), "cast": [who]}

    chosen = Page().paint(make_setting(request), 1.0)

    assert chosen[..., :3].std() > 10
    assert difference(chosen, picture(name, mood="tense")) > 3


@pytest.mark.parametrize("head", get_args(Head))
def test_portrait(head: Head) -> None:
    png = portrait(Character(head=head, jacket="#00ff00"))

    image = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(png)).toarray()
    assert image.shape == (600, 400, 4)
    assert image[0, 0, 3] == 0, "the background is not clear"
    assert (image[..., 3] == 255).mean() > 0.1
    green = (image[..., 1] > 90) & (image[..., 0] < 60) & (image[..., 2] < 60)
    assert green.mean() > 0.02


def test_portraits_differ() -> None:
    faces = [portrait(Character(face=face)) for face in get_args(Face)]
    heads = [portrait(Character(head=head)) for head in get_args(Head)]

    assert len(set(faces)) == len(faces)
    assert len(set(heads)) == len(heads)


def test_several_painters_make_one_film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(drawn, "WORKERS", 3)
    monkeypatch.setattr(drawn, "LEAST_FRAMES", 5)

    file = Drawn().fetch(
        Picture(source="drawn", ref="map#0", kind="video"), WISH, Fetch(tmp_path, "scene")
    )

    frames = [
        f for _, f in ffmpeg.read_frames(file, start_s=0, end_s=2, fps=30, width=54, height=96)
    ]
    assert len(frames) == 31
    # No picture twice or missing where the parts meet.
    steps = [difference(a, b) for a, b in itertools.pairwise(frames)]
    assert max(steps) < 6 * (sum(steps) / len(steps))
    assert [f.name for f in tmp_path.iterdir()] == ["scene.mp4"]


def test_the_server_does_not_load_the_drawing_library() -> None:
    code = "import sys, trendknip.create.pictures.registry; print('skia' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)

    assert done.stdout.strip() == "False"
