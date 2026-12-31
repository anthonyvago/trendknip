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
from scene_lines import LINES, Line

from trendknip.create.look import Camera, Character, Face, Head, Look, Palette
from trendknip.create.model import Picture
from trendknip.create.pictures import drawn
from trendknip.create.pictures.base import Fetch, PictureError, Wish
from trendknip.create.pictures.drawing.choice import (
    NAMES,
    details_of,
    mood_of,
    shows_of,
    video_mood,
)
from trendknip.create.pictures.drawing.details import Details
from trendknip.create.pictures.drawing.figures import Cast
from trendknip.create.pictures.drawing.painter import Page, make_setting
from trendknip.create.pictures.drawing.portrait import portrait
from trendknip.create.pictures.drawing.settings import SETTINGS
from trendknip.create.pictures.drawn import Drawn
from trendknip.create.shows import Action, Kind, Place, Shot, Shows, Time, Who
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


def staged(t: float = 2.6, **given: object) -> np.ndarray:
    shows = Shows.model_validate({"place": "town"} | given).model_dump()
    return picture("stage", t, details=Details(shows=shows))


def test_everything_on_the_lists_can_be_drawn() -> None:
    """And looks different, so no word of the writer does nothing."""
    places = [staged(place=place) for place in get_args(Place)]
    kinds = [staged(things=[{"kind": kind}]) for kind in get_args(Kind)]
    actions = [staged(1.2, action=a, things=[{"kind": "letter"}]) for a in get_args(Action)]
    shots = [staged(1.0, shot=shot) for shot in get_args(Shot)]
    times = [staged(time=time) for time in get_args(Time)]
    people = [staged(who=who) for who in get_args(Who)]

    # Without a boat the sea is a beach, and a window and a map are plain with things in it.
    same = {"beach", "sea", "plain", "window", "map"}
    places = [p for p, name in zip(places, get_args(Place), strict=True) if name not in same]
    # Without a tower, climbing is jumping.
    actions = [a for a, name in zip(actions, get_args(Action), strict=True) if name != "climbs"]
    for group in (places, kinds, actions, shots, times, people):
        for one, other in itertools.combinations(group, 2):
            assert difference(one, other) > 0.3


def test_the_word_on_a_sign() -> None:
    sign = {"kind": "sign"}
    words = [staged(things=[sign | {"word": word}]) for word in ("", "STOP", "WWWWWWWWWW")]

    assert difference(words[0], words[1]) > 0.02
    assert difference(words[1], words[2]) > 0.02


@pytest.mark.parametrize("line", LINES, ids=[line.spoken[:30] for line in LINES])
def test_the_drawing_a_person_expects(line: Line) -> None:
    shows = shows_of(replace(WISH, text=line.wish, spoken=line.spoken, scene=1))

    assert line.place is None or shows.place in line.place.split("|")
    assert shows.who in line.who.split("|")
    assert shows.action in line.action.split("|")
    kinds = [thing.kind for thing in shows.things]
    assert set(line.things) <= set(kinds)
    assert len(kinds) <= len(line.things) + 1


def test_what_is_spoken_corrects_the_writer() -> None:
    wrong = Shows(place="town", who="one", action="stands")
    story = (("Leo ran a course.", Shows(place="course")), ("He opened a red door.", wrong))

    shows = shows_of(
        replace(WISH, spoken="He opened a red door.", shows=wrong, scene=1, story=story)
    )

    assert (shows.action, shows.things[0].kind, shows.things[0].colour) == ("opens", "door", "red")


def test_a_story_of_the_user_stays_in_its_place() -> None:
    texts = (
        "Leo walked into the forest.",
        "He heard something.",
        "It was a door.",
        "Night fell.",
        "He waited.",
    )
    story = tuple((text, None) for text in texts)
    wishes = [replace(WISH, text="", spoken=t, scene=i, story=story) for i, t in enumerate(texts)]

    shown = [shows_of(wish) for wish in wishes]

    assert {shows.place for shows in shown} == {"forest"}
    assert shown[4].time == "night"
    assert len({shows.shot for shows in shown}) > 1


@pytest.mark.parametrize(
    ("spoken", "gone", "there"),
    [
        ("The door was gone.", {"door"}, set()),
        ("There was no key in the chest.", {"key"}, {"chest"}),
        ("De sleutel was verdwenen. Er lag een brief.", {"key"}, {"letter"}),
        ("Never touch the clock!", set(), {"clock"}),
        ("The crown was not there.", {"crown"}, set()),
    ],
)
def test_what_is_gone_is_not_drawn(spoken: str, gone: set[str], there: set[str]) -> None:
    given = Shows.model_validate({"place": "town", "things": [{"kind": k} for k in gone]})

    kinds = {t.kind for t in shows_of(replace(WISH, spoken=spoken, text="", shows=given)).things}

    assert not kinds & gone
    assert there <= kinds


def test_a_lamp_goes_out_within_the_scene() -> None:
    wish = replace(WISH, text="", spoken="Suddenly the lamp went out.", duration_s=4)
    details = details_of(wish, shows_of(wish))

    before, after = (picture("stage", t, details=details) for t in (0.6, 2.0))

    assert details.switch == "off"
    assert after[..., :3].mean() < before[..., :3].mean() * 0.8


@pytest.mark.parametrize(
    ("spoken", "feeling"),
    [
        ("She was so scared.", "tense"),
        ("The two brothers did not say a word.", "plain"),
        ("A train was waiting behind the house.", "surprised"),
        ("Leo walked home.", ""),
        ("Everybody laughed and cheered.", "happy"),
    ],
)
def test_faces(spoken: str, feeling: str) -> None:
    wish = replace(WISH, text="", spoken=spoken)

    assert details_of(wish, shows_of(wish)).feeling == feeling


def test_a_story_without_the_fixed_words() -> None:
    """As a small model writes it: only the place, the same for every scene."""
    lines = (
        "Leo found a purple crystal glowing with light.",
        "The cave walls shifted around him.",
        "Leo touched the crystal.",
        "A small, winged creature emerged from the crystal.",
    )
    story = tuple((line, None) for line in lines)
    wishes = [
        replace(WISH, text="Rainbow Crystal Cave", spoken=line, scene=i, story=story)
        for i, line in enumerate(lines)
    ]

    shown = [shows_of(wish) for wish in wishes]

    assert {shows.place for shows in shown} == {"cave"}
    crystals = [thing for shows in shown for thing in shows.things if thing.kind == "crystal"]
    assert {thing.colour for thing in crystals} == {"purple"}
    assert "wall" not in {thing.kind for thing in shown[1].things}
    assert shown[2].action == "points"
    assert shown[3].things[0].kind == "creature"
    assert len({video_mood(wish) for wish in wishes}) == 1, "another colour in the same place"


@pytest.mark.parametrize(
    ("spoken", "colour"),
    [
        ("Mia found a golden feather between the books.", "gold"),
        ("Ze vond een oude blauwe veer op straat.", "blue"),
        ("She saw a boy.", "nothing"),
        ("He saw the forest.", "nothing"),
        ("Leo walked home.", "nothing"),
    ],
)
def test_a_thing_without_a_drawing_glows(spoken: str, colour: str) -> None:
    things = shows_of(replace(WISH, text="", spoken=spoken)).things

    if colour == "nothing":
        assert things == []
    else:
        assert [(thing.kind, thing.colour) for thing in things] == [("block", colour)]


def test_never_empty_at_first_and_once_at_most() -> None:
    empty = Shows(place="corridor", who="nobody")
    story = (("It was empty.", empty),) * 3

    who = [
        shows_of(
            replace(WISH, text="", spoken="It was empty.", shows=empty, scene=i, story=story)
        ).who
        for i in range(3)
    ]

    assert who[0] == "one"
    assert who.count("nobody") <= 1


def test_the_same_scene_again_gives_another_variant() -> None:
    used: list[Picture] = []
    for _ in range(3):
        found = Drawn().find(replace(WISH, text="a green door in a forest", spoken=""), used)
        assert found is not None
        used.append(found)

    assert [p.ref for p in used] == [f"stage:forest#{n}" for n in range(3)]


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
    plain = replace(WISH, text="", spoken="", subject="a story", look=LOOK)

    assert shows_of(plain).place == "sea"
    assert shows_of(replace(plain, text="a computer in a bedroom")).place == "room"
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


def test_new_people_wear_the_colours_of_the_look() -> None:
    red = np.array((1.0, 0.0, 0.0))
    cast = Cast(np.random.default_rng(3), colours=[red])

    first, second = cast.next(), cast.next()

    for who in (first, second):
        assert who.jacket[0] == max(who.jacket)
        assert who.jacket[1] == who.jacket[2]
    assert not np.array_equal(first.jacket, second.jacket)
