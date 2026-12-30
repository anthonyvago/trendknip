"""Read .srt files, which come from anywhere and can hold anything.

A line at a time, with patterns that never look at a character twice. Regular
expressions that scan ahead over the whole text take minutes on a small file full of
blank lines or brackets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

#: Hours of speech fit in this.
MAX_BYTES = 1024 * 1024

_TIME = r"(\d{1,3}):(\d{1,2}):(\d{1,2})[,.](\d{1,3})"
_TIMES = re.compile(rf"\s*{_TIME}\s*-->\s*{_TIME}")

#: ``<i>`` and ``{\an8}``. Without the opening character inside, a row of those cannot
#: make every one of them scan to the end.
_MARKUP = re.compile(r"<[^<>]*>|\{[^{}]*\}")


class BadSubtitles(ValueError):
    """The file is not a usable .srt."""


@dataclass
class Cue:
    start_s: float
    end_s: float
    #: Lines of plain text, without markup.
    text: str


def read(path: Path) -> str:
    """The text of the file. Most are UTF-8; older ones use the Windows character set."""
    try:
        if path.stat().st_size > MAX_BYTES:
            raise BadSubtitles("The file is too large.")
        data = path.read_bytes()
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
    except (OSError, ValueError) as exc:
        raise BadSubtitles(str(exc)) from exc
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def parse(text: str) -> list[Cue]:
    """Every subtitle with a time and text. Anything else in the file is skipped."""
    found: list[tuple[float, float, list[str]]] = []
    for line in text.splitlines():
        if match := _TIMES.match(line):
            if found:
                _drop_number(found[-1][2])
            numbers = match.groups()
            found.append((_seconds(numbers[:4]), _seconds(numbers[4:]), []))
        elif found and line.strip():
            found[-1][2].append(line.strip())

    cues = [Cue(start, end, _MARKUP.sub("", "\n".join(lines))) for start, end, lines in found]
    return [cue for cue in cues if cue.end_s > cue.start_s and cue.text.strip()]


def _drop_number(lines: list[str]) -> None:
    """The last line before a time is the number of the next subtitle."""
    if lines and lines[-1].isdecimal():
        lines.pop()


def _seconds(parts: tuple[str, ...]) -> float:
    hours, minutes, seconds, fraction = parts
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + float(f"0.{fraction}")
