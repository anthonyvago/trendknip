"""File names that work on macOS and Windows."""

from __future__ import annotations

from pathlib import Path

import pytest

from trendknip.pipeline.filenames import fill_pattern, free_path, safe_stem


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Waarom dit werkt: deel 2/3?", "Waarom dit werkt deel 2 3"),
        ('<a>|"b"*?', "a b"),
        ("../../etc/passwd", "etc passwd"),
        ("C:\\Windows\\x", "C Windows x"),
        ("...hidden", "hidden"),
        ("ends with a dot. ", "ends with a dot"),
        ("line\nbreak\tand\x00null", "line break and null"),
        ("right\u202eto left", "rightto left"),
        ("CON", "_CON"),
        ("nul.txt", "_nul.txt"),
        ("com1", "_com1"),
        ("Lpt9.a.b", "_Lpt9.a.b"),
        ("console", "console"),
        ("café 日本 🎬", "café 日本 🎬"),
        ("", "clip"),
        ("???", "clip"),
    ],
)
def test_safe_stem(text: str, expected: str) -> None:
    assert safe_stem(text) == expected


def test_long_names_are_cut() -> None:
    assert len(safe_stem("a" * 500)) == 100
    # File systems count bytes, and must not get half a character.
    assert len(safe_stem("日" * 500).encode()) <= 200


def test_decomposed_letters_are_joined() -> None:
    assert safe_stem("cafe\u0301") == "café"


def test_pattern() -> None:
    values = {"title": "Hi {rank}", "rank": "3", "ratio": "9x16", "date": "d", "project": "p"}

    # A placeholder inside a title is not filled in, and unknown ones stay visible.
    assert fill_pattern("{title}_{ratio} {other} {0.x}", values) == "Hi {rank}_9x16 {other} {0.x}"


def test_never_an_existing_file(tmp_path: Path) -> None:
    (tmp_path / "clip.mp4").touch()
    (tmp_path / "clip (2).srt").touch()

    assert free_path(tmp_path, "clip", (".mp4",)).name == "clip (2).mp4"
    # With subtitles both names have to be free, so the two files keep the same name.
    assert free_path(tmp_path, "clip", (".mp4", ".srt")).name == "clip (3).mp4"


def test_a_long_folder_leaves_less_room() -> None:
    folder = Path("/" + "x" * 180)

    assert len(str(free_path(folder, "a" * 200, (".mp4", ".srt")))) <= 250
