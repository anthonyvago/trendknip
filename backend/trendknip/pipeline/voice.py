"""The user's own voice in a clip (SPECIFICATION.md, 8.7).

An introduction comes before the clip. A comment comes over it, and turns its sound down.
Where each of them goes, how loud the clip is meanwhile, and which captions show is worked
out here. ``frontend/src/features/editor/voice/layout.ts`` holds the same rules for the
preview; ``tests/data/voice.json`` tests both. All times are seconds of the finished clip,
unless a name says otherwise.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

import numpy as np

from ..db.models import VoicePart
from .splice import CHANNELS
from .timeline import Timeline
from .transcript import Word

#: How loud the clip stays under a comment, which is 18 dB softer.
DUCKED = 0.126
#: How long the sound of the clip takes to go down before a comment, and to come back.
RAMP_S = 0.25
#: At both ends of a recording, and where the clip starts after an introduction.
FADE_S = 0.01
#: How many samples are mixed at a time: ten seconds.
PIECE = 480_000


@dataclass(frozen=True)
class Placed:
    """A recording at its place in the finished clip."""

    part: VoicePart
    start_s: float
    end_s: float


@dataclass(frozen=True)
class Spoken:
    """What an export needs of a placed recording."""

    start_s: float
    end_s: float
    sound: Path
    #: In the time of the recording.
    words: list[Word]


def intro_length(parts: Sequence[VoicePart]) -> float:
    return next((part.duration_s for part in parts if part.place == "before"), 0.0)


def place(timeline: Timeline, parts: Sequence[VoicePart]) -> list[Placed]:
    """The recordings that are heard, in order.

    A comment starts at its moment of the video, or earlier when the clip would end before
    the comment does. Comments never talk through each other. One whose moment is not in
    the clip is left out.
    """
    placed = [Placed(p, 0.0, p.duration_s) for p in parts if p.place == "before"][:1]
    free_s, length_s = timeline.intro_s, timeline.duration_s
    comments = [
        part
        for part in parts
        if part.place == "over" and timeline.start_s <= part.at_s < timeline.end_s
    ]
    for part in sorted(comments, key=lambda comment: comment.at_s):
        start_s = max(free_s, min(timeline.to_clip(part.at_s), length_s - part.duration_s))
        free_s = min(length_s, start_s + part.duration_s)
        if free_s > start_s:
            placed.append(Placed(part, start_s, free_s))
    return placed


def gain_at(comments: Sequence[tuple[float, float]], time_s: float) -> float:
    """How loud the clip itself is, 0..1, with comments from and until these moments."""
    gain = 1.0
    for start_s, end_s in comments:
        away = max(start_s - time_s, time_s - end_s, 0.0)
        gain = min(gain, DUCKED + (1 - DUCKED) * min(1.0, away / RAMP_S))
    return gain


def with_voice(words: Sequence[Word], spoken: Sequence[Spoken]) -> list[Word]:
    """The captions of the clip and of the voice together.

    ``words`` are those of the clip itself. During a comment only the comment has captions.
    """
    found: list[Word] = []
    for word in words:
        middle = (word.start + word.end) / 2
        if any(voice.start_s <= middle < voice.end_s for voice in spoken):
            continue
        for voice in spoken:
            if word.start < voice.start_s:
                word = replace(word, end=min(word.end, voice.start_s))
            elif word.start < voice.end_s:
                word = replace(word, start=voice.end_s)
        found.append(word)
    for number, voice in enumerate(spoken):
        found += [
            # Another speaker, so a caption never holds words of both.
            Word(
                word.text,
                voice.start_s + word.start,
                min(voice.end_s, voice.start_s + word.end),
                speaker=f"voice-{number}",
            )
            for word in voice.words
            if voice.start_s + word.start < voice.end_s
        ]
    return sorted(found, key=lambda word: word.start)


class Sound(Protocol):
    """Stereo samples (32-bit float), of which a slice can be read. An array is one."""

    def __len__(self) -> int: ...

    def __getitem__(self, part: slice, /) -> np.ndarray: ...


def mix(
    clip: Sound,
    voices: Sequence[tuple[Sound, float]],
    intro_s: float,
    rate: int,
    *,
    piece: int = PIECE,
) -> Iterator[np.ndarray]:
    """Put recordings before and over the sound of a clip.

    ``voices`` are recordings and when each starts. What goes on after the clip is cut.
    Gives the result in pieces, so the memory it takes does not grow with the clip.
    """
    lead = round(intro_s * rate)
    total = lead + len(clip)
    placed = []
    for sound, start_s in voices:
        start = round(start_s * rate)
        placed.append((start, start + min(len(sound), max(0, total - start)), sound))

    comments = [(start / rate, end / rate) for start, end, _ in placed if start >= lead]
    moments = sorted({0.0, total / rate, *_corners(comments)})
    gains = [gain_at(comments, moment) for moment in moments]
    fade = round(FADE_S * rate)

    for begin in range(0, total, piece):
        end = min(total, begin + piece)
        result = np.zeros((end - begin, CHANNELS), np.float32)
        if end > lead:
            own = max(begin, lead)
            samples = clip[own - lead : end - lead].astype(np.float32)
            if lead:
                samples *= _rise(own - lead, end - lead, min(len(clip), fade))
            result[own - begin :] = samples
        if comments:
            # The gain is straight between its corners.
            times = np.arange(begin, end, dtype=np.float64) / rate
            result *= np.interp(times, moments, gains).astype(np.float32)[:, None]
        for start, stop, sound in placed:
            first, last = max(begin, start), min(end, stop)
            if first >= last:
                continue
            samples = sound[first - start : last - start].astype(np.float32)
            length = min(stop - start, fade)
            samples *= _rise(first - start, last - start, length)
            samples *= _rise(stop - last, stop - first, length)[::-1]
            result[first - begin : last - begin] += samples
        yield result


def _corners(comments: Sequence[tuple[float, float]]) -> list[float]:
    corners = [
        moment
        for start_s, end_s in comments
        for moment in (start_s - RAMP_S, start_s, end_s, end_s + RAMP_S)
    ]
    # Between two comments close together the sound turns halfway.
    corners += [
        (before[1] + after[0]) / 2 for before, after in zip(comments, comments[1:], strict=False)
    ]
    return [moment for moment in corners if moment >= 0]


def _rise(first: int, last: int, length: int) -> np.ndarray:
    """The volume of samples ``first`` to ``last`` of sound that comes up over ``length``."""
    volume = np.ones(last - first, np.float32)
    rising = np.arange(first, min(last, length), dtype=np.float32)
    volume[: len(rising)] = (rising + 0.5) / max(1, length)
    return volume[:, None]
