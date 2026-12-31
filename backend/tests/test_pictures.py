"""Slides and fades, on drawn pictures and on a real video."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest import mock

import numpy as np
import pytest
from framing_scenes import fade, film, slide
from media_files import run_ffmpeg

from trendknip.pipeline.reframe import looking, pictures
from trendknip.pipeline.reframe.pictures import Picture, fades, is_cut_off_slide, soft_cuts

#: Upright, out of the middle of a wide picture.
UPRIGHT = (0.342, 0.0, 0.658, 1.0)


def read(image: Callable[[float], np.ndarray], seconds: float = 6) -> list[Picture]:
    reader = pictures.Reader()
    return [reader.read(i / 5, image(i / 5)) for i in range(round(seconds * 5))]


@pytest.mark.parametrize("length", [0.7, 1.0, 1.5])
def test_a_fade_is_found_halfway(length: float) -> None:
    found = read(lambda t: fade(film(1), film(2), (t - 2) / length))
    assert fades(found, []) == [pytest.approx(2 + length / 2, abs=0.11)]


def test_a_fade_through_black_is_two_changes() -> None:
    black = np.zeros((540, 960, 3), dtype=np.uint8)
    found = read(lambda t: fade(film(1), black, t - 1) if t < 2.4 else fade(black, film(2), t - 3))
    assert fades(found, []) == [pytest.approx(1.5, abs=0.15), pytest.approx(3.5, abs=0.15)]


def test_a_wipe() -> None:
    def wipe(t: float) -> np.ndarray:
        edge = round(960 * min(1, max(0, (t - 2) / 0.5)))
        return np.concatenate([slide()[:, :edge], film(1)[:, edge:]], axis=1)

    assert soft_cuts(read(wipe), []) == [pytest.approx(2.25, abs=0.2)]
    # A cut in the same place was found already.
    assert soft_cuts(read(wipe), [2.2]) == []


@pytest.mark.parametrize(
    "image",
    [
        lambda t: film(1),
        lambda t: film(1 if t < 2.5 else 2),
        lambda t: film(1, moved=t * 80),
        lambda t: slide(int(t / 1.5)),
        lambda t: np.full((540, 960, 3), 255, dtype=np.uint8) if 2 <= t < 2.3 else film(1),
    ],
    ids=["nothing happens", "a cut", "the camera moves", "one slide after another", "a flash"],
)
def test_something_else_is_no_fade(image: Callable[[float], np.ndarray]) -> None:
    assert fades(read(image), []) == []


@pytest.mark.parametrize(
    ("image", "window", "whole"),
    [
        (lambda t: slide(), UPRIGHT, True),
        (lambda t: slide(int(t)), UPRIGHT, True),
        # Nothing of it is lost.
        (lambda t: slide(), (0.0, 0.0, 1.0, 1.0), False),
        (lambda t: film(1), UPRIGHT, False),
        (lambda t: film(1, moved=t * 60), UPRIGHT, False),
        # A dark stage has few colours, but no edges at the sides.
        (lambda t: np.full((540, 960, 3), 12, dtype=np.uint8), UPRIGHT, False),
    ],
    ids=["slide", "slides", "fits", "film", "moving film", "dark"],
)
def test_slides(
    image: Callable[[float], np.ndarray], window: tuple[float, float, float, float], whole: bool
) -> None:
    assert is_cut_off_slide(read(image), window) is whole


@pytest.mark.slow
def test_cuts_and_fades_in_a_real_video(tmp_path: Path) -> None:
    video = tmp_path / "video.mp4"
    source = ("-f", "lavfi", "-t", "3", "-i")
    run_ffmpeg(
        *(*source, "testsrc2=s=640x360:r=25", *source, "smptebars=s=640x360:r=25"),
        *(*source, "color=0x305030:s=640x360:r=25"),
        "-filter_complex",
        "[0]setsar=1[a];[1]setsar=1[b];[2]setsar=1[c];"
        "[a][b]xfade=duration=1:offset=2,settb=1/25[ab];[c]settb=1/25[d];"
        "[ab][d]concat=n=2,format=yuv420p",
        str(video),
    )
    with mock.patch.object(looking, "FaceFinder") as finder:
        finder.return_value.find.return_value = []
        seen = looking.look(video, start_s=0, end_s=8, width=640, height=360)

    assert [shot.start_s for shot in seen.shots] == [0, pytest.approx(2.5, abs=0.12), 5]
    assert len(seen.pictures) == 40
