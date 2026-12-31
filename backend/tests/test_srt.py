"""Reading .srt files, including files made to be slow."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from trendknip.pipeline import srt, transcribe

TIMES = "00:00:01,000 --> 00:00:03,500"


def test_reads_text_and_times() -> None:
    text = (
        f"1\n{TIMES}\n<i>Hallo</i> {{\\an8}}daar\n42 mensen\n\n"
        "2\n00:01:00.5 --> 0:1:2,25 X1:9\nDag\n7"
    )

    first, second = srt.parse(text)

    assert (first.start_s, first.end_s, first.text) == (1.0, 3.5, "Hallo daar\n42 mensen")
    assert (second.start_s, second.end_s, second.text) == (60.5, 62.25, "Dag\n7")


def test_skips_what_makes_no_sense() -> None:
    text = (
        f"WEBVTT\n\nno time\n{TIMES}\n\n00:00:05,000 --> 00:00:04,000\nbackwards\n{TIMES}\n<b></b>"
    )

    assert srt.parse(text) == []


@pytest.mark.parametrize(
    "filler",
    [
        "\n",
        " ",
        "\t\n",
        "<",
        "[",
        "{",
        "<a",
        "00:",
        "1\n",
        f"{TIMES}\n",
        "- ",
        ">>",
        "- [\n",
        "x\n",
    ],
)
def test_no_file_takes_long(tmp_path: Path, filler: str) -> None:
    """These took from seconds to an hour, and the whole backend stood still."""
    file = tmp_path / "slow.srt"
    head = f"1\n{TIMES}\nHallo "
    file.write_text(head + filler * ((srt.MAX_BYTES - len(head)) // len(filler)), newline="\n")

    started = time.process_time()
    transcribe.load_subtitles(file)

    assert time.process_time() - started < 3


def test_a_file_that_is_too_large_is_not_read(tmp_path: Path) -> None:
    file = tmp_path / "large.srt"
    file.write_text("x" * (srt.MAX_BYTES + 1))

    with pytest.raises(srt.BadSubtitles):
        srt.read(file)
