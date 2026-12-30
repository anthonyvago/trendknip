"""Where the words of a caption go. The same cases as in the interface, and more."""

from __future__ import annotations

import random

import pytest

from trendknip.pipeline.caption_layout import Layout, font_metrics, lay_out

FRAMES = [(1080, 1920), (1080, 1080), (1920, 1080)]
TEXT = """de het een van in is dat op te en zijn met voor niet aan er om dan ook als maar bij nog
uit opdrachtgever vertaalbestanden geraadpleegd december tenzij ontwikkelingen technologische
verantwoordelijkheid samenwerking allereerste betaalde vijftig euro"""
WORDS = TEXT.split()


def layout(texts: list[str], font: str = "Anton", **changes) -> Layout:
    options = {"frame": (1080, 1920), "size": 0.062, "position": 0.24, "grow": 1.18, "edge": 5.0}
    return lay_out(texts, font_metrics(font), **(options | changes))


def width_while_spoken(result: Layout, line: int, word: int, font: str, grow: float) -> float:
    """What the line measures on screen, straight from the font."""
    metrics = font_metrics(font)
    em = result.line_height / metrics.line_height
    pieces = result.lines[line].pieces
    widths = [metrics.width(p.text) * em * (grow if p.word == word else 1) for p in pieces]
    return sum(widths) + metrics.width(" ") * em * (len(pieces) - 1)


@pytest.mark.parametrize("font", ["Anton", "Inter", "Archivo"])
@pytest.mark.parametrize("frame", FRAMES)
def test_every_line_fits_whichever_word_is_spoken(font: str, frame: tuple[int, int]) -> None:
    choose = random.Random(3)
    room = frame[0] - 0.06 * frame[1]
    for _ in range(300):
        texts = choose.choices(WORDS, k=choose.randint(1, 8))
        result = layout(texts, font, frame=frame)

        shown = [piece.text for line in result.lines for piece in line.pieces]
        assert shown == texts
        for number in range(len(result.lines)):
            for word in range(len(texts)):
                assert width_while_spoken(result, number, word, font, 1.18) <= room + 0.01


def test_a_long_word_makes_the_caption_smaller() -> None:
    normal = layout(["kost", "geld"])
    long = layout(["een", "arbeidsongeschiktheidsverzekering".upper(), "kost", "geld"])

    assert 0.6 * normal.line_height < long.line_height < normal.line_height
    line = next(i for i, x in enumerate(long.lines) if any(p.word == 1 for p in x.pieces))
    assert width_while_spoken(long, line, 1, "Anton", 1.18) == pytest.approx(1080 - 0.06 * 1920)


def test_a_word_that_never_fits_is_cut() -> None:
    address = "www.voorbeeld.nl/" + "heel/lang/adres/" * 8

    result = layout([address, "dus"])

    pieces = [piece for line in result.lines for piece in line.pieces if piece.word == 0]
    assert len(pieces) > 2
    assert "".join(piece.text for piece in pieces) == address
    assert result.line_height == pytest.approx(0.6 * 0.062 * 1920)
    assert [p.start for p in pieces[1:]] == pytest.approx([p.end for p in pieces[:-1]])
    assert (pieces[0].start, pieces[-1].end) == (0, pytest.approx(1))
    for number, line in enumerate(result.lines):
        for piece in line.pieces:
            assert width_while_spoken(result, number, piece.word, "Anton", 1.18) <= 965


def test_accents_and_joined_emoji_are_not_cut_apart() -> None:
    result = layout(["e\u0301" * 200 + "👨\u200d👩\u200d👧" * 40])

    for line in result.lines:
        for piece in line.pieces:
            assert piece.text[0] != "\u0301"
            assert not piece.text.endswith("\u200d")
            assert piece.text[0] != "\u200d"


@pytest.mark.parametrize("position", [0, 0.24, 0.9, 1])
@pytest.mark.parametrize(
    "texts", [["Ja."], ["technologische", "ontwikkelingen", "veranderen", "hun"]]
)
def test_always_inside_the_picture(position: float, texts: list[str]) -> None:
    result = layout(texts, position=position)

    assert result.box.y >= -0.01
    assert result.box.y + result.box.height <= 1920.01
    if position == 0.24:
        descent = font_metrics("Anton").descent / font_metrics("Anton").line_height
        bottom = result.lines[-1].baseline + descent * result.line_height
        assert bottom == pytest.approx(1920 * 0.76)


def test_nothing_to_show() -> None:
    assert layout([""]).lines[0].pieces == []
