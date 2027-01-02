"""What counts as silence, for loud and soft recordings, on generated sounds."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from media_files import write_wav

from trendknip.pipeline import quiet

RATE = 16_000
#: Four sentences of six words, with 1.5 seconds between the sentences.
WORDS = [
    (round(sentence * 3.3 + word * 0.3, 3), round(sentence * 3.3 + word * 0.3 + 0.25, 3))
    for sentence in range(4)
    for word in range(6)
]
GAPS = [(a[1], b[0]) for a, b in zip(WORDS, WORDS[1:], strict=False) if b[0] - a[1] > 0.5]
TIMES = np.arange(round((WORDS[-1][1] + 0.5) * RATE)) / RATE
#: The loudest point of the speech, in dBFS.
PEAKS = (-3, -9, -15, -20, -24)


def tones(*frequencies: float) -> np.ndarray:
    return np.sum([np.sin(2 * np.pi * f * TIMES + f) for f in frequencies], axis=0)


def noise(slope: float = 0) -> np.ndarray:
    """White noise, or deeper noise with a higher slope."""
    spectrum = np.fft.rfft(np.random.default_rng(1).normal(size=TIMES.size))
    frequencies = np.maximum(np.fft.rfftfreq(TIMES.size, 1 / RATE), 20)
    return np.fft.irfft(spectrum / frequencies**slope, TIMES.size)


def bursts(per_second: float, sharpness: int = 1) -> np.ndarray:
    return np.maximum(0, np.sin(2 * np.pi * per_second * TIMES)) ** sharpness


def hum(mains: int) -> np.ndarray:
    return np.sum([tones(mains * k) / k for k in range(1, 9)], axis=0)


SOUNDS: dict[str, Callable[[], np.ndarray]] = {
    "laughter": lambda: noise() * bursts(4.5),
    "laughter with a voice": lambda: np.sign(tones(260)) * bursts(3.3, 2),
    "slow chuckles": lambda: noise() * bursts(1.4, 4),
    "music": lambda: tones(220, 277, 330) * (0.6 + 0.4 * np.sin(4 * np.pi * TIMES)),
    "one long chord": lambda: tones(196, 247, 294, 392),
    "a chord in noise": lambda: tones(196, 247, 294, 392) + 0.5 * noise(),
    "drums": lambda: noise() * np.exp(-((TIMES * 2) % 1) * 8),
}
BACKGROUNDS: dict[str, Callable[[], np.ndarray]] = {
    "nothing": lambda: np.zeros(TIMES.size),
    "hiss": noise,
    "room": lambda: noise(0.5),
    "rumble": lambda: noise(1),
    "hum 50": lambda: hum(50),
    "hum 60": lambda: hum(60),
    "fan": lambda: noise(0.5) / noise(0.5).std() + 0.25 * tones(237),
}


def at(sound: np.ndarray, peak: float) -> np.ndarray:
    return sound / max(np.abs(sound).max(), 1e-9) * 10 ** (peak / 20)


def speech(peak: float) -> np.ndarray:
    sound = np.zeros(TIMES.size)
    voice = tones(120, 240, 360, 480, 700, 1100)
    for start, end in WORDS:
        inside = (start <= TIMES) & (end > TIMES)
        sound[inside] = voice[inside] * np.sin(np.pi * (TIMES[inside] - start) / (end - start))
    return at(sound, peak)


def cut(sound: np.ndarray, folder: Path) -> list[float]:
    """Which part of every gap counts as silence."""
    file = folder / "sound.wav"
    write_wav(file, sound)
    with quiet.Recording(file) as recording:
        found = quiet.find(recording, WORDS, GAPS, shortest_s=0.5)
    return [
        sum(end - start for start, end in spans) / (gap[1] - gap[0])
        for gap, spans in zip(GAPS, found, strict=True)
    ]


@pytest.mark.parametrize("name", SOUNDS)
@pytest.mark.parametrize("peak", PEAKS)
def test_laughter_and_music_stay(name: str, peak: float, tmp_path: Path) -> None:
    for below in (10, 15, 20, 25):
        sound = speech(peak) + at(SOUNDS[name](), peak - below)
        assert cut(sound, tmp_path) == [0, 0, 0], below


@pytest.mark.parametrize("name", BACKGROUNDS)
@pytest.mark.parametrize("peak", PEAKS)
def test_real_pauses_go(name: str, peak: float, tmp_path: Path) -> None:
    for below in (30, 40):
        sound = speech(peak) + at(BACKGROUNDS[name](), peak - below)
        assert min(cut(sound, tmp_path)) > 0.9, below


@pytest.mark.parametrize("name", SOUNDS)
@pytest.mark.parametrize("peak", PEAKS)
def test_a_sound_in_one_gap_only(name: str, peak: float, tmp_path: Path) -> None:
    start, end = GAPS[1]
    inside = (start <= TIMES) & (end > TIMES)
    for below in (10, 15, 20, 25):
        room = at(noise(0.5), peak - 40)
        before, there, after = cut(
            speech(peak) + room + at(SOUNDS[name](), peak - below) * inside, tmp_path
        )
        assert there == 0, below
        assert min(before, after) > 0.9, below


#: In dB, against the loudest point of the speech. The room of a hall, not of a studio.
ROOM = -42


def in_a_room(sound: np.ndarray) -> np.ndarray:
    """In the second gap, on top of a room that is never quite steady."""
    swell = 1 + 0.6 * np.sin(2 * np.pi * 0.7 * TIMES)
    return speech(-9) + at(noise(0.5) * swell, -9 + ROOM) + sound


def in_the_gap(after_s: float, length_s: float) -> np.ndarray:
    """A sound that swells and fades, from this long after the last word."""
    start = GAPS[1][0] + after_s
    inside = (start <= TIMES) & (start + length_s > TIMES)
    return inside * np.sin(np.pi * np.clip((TIMES - start) / length_s, 0, 1))


@pytest.mark.parametrize(
    ("sound", "goes"),
    [
        # Real recordings are full of these. They used to keep nearly every pause in.
        (at(noise() * in_the_gap(0.8, 0.35), -9 - 28), True),  # breathing in
        (at(noise() * in_the_gap(0.7, 0.08), -9 - 14), True),  # a click
        # But these are something to hear.
        (at(noise() * in_the_gap(0.6, 0.5), -9 - 14), False),  # a loud sigh
        (at(tones(150, 300, 450) * in_the_gap(0.7, 0.3), -9 - 14), False),  # a soft word
        (at(noise() * sum(in_the_gap(t, 0.2) for t in (0.3, 0.65, 1.0)), -9 - 20), False),
    ],
)
def test_one_small_sound_does_not_keep_a_pause(
    sound: np.ndarray, goes: bool, tmp_path: Path
) -> None:
    before, there, after = cut(in_a_room(sound), tmp_path)

    assert min(before, after) > 0.9
    assert there > 0.9 if goes else there < 0.6


def test_steady_applause_stays(tmp_path: Path) -> None:
    start, end = GAPS[1]
    inside = (start <= TIMES) & (end > TIMES)
    sound = speech(-15) + at(noise(0.5), -55) + at(noise(), -40) * inside

    assert [part > 0.9 for part in cut(sound, tmp_path)] == [True, False, True]


def test_a_silence_after_a_laugh_goes(tmp_path: Path) -> None:
    start, _ = GAPS[1]
    laugh = at(SOUNDS["laughter"](), -35) * ((start <= TIMES) & (start + 0.4 > TIMES))

    before, there, after = cut(speech(-15) + laugh, tmp_path)

    assert min(before, after) > 0.9
    assert 0.6 < there < 0.8


def test_without_words_or_gaps(tmp_path: Path) -> None:
    file = tmp_path / "sound.wav"
    write_wav(file, speech(-9))
    with quiet.Recording(file) as recording:
        assert quiet.find(recording, [], [], shortest_s=0.5) == []
        assert quiet.find(recording, WORDS, [], shortest_s=0.5) == []
        # After the end of the sound.
        assert quiet.find(recording, WORDS, [(90, 95)], shortest_s=0.5) == [[]]


def test_a_silence_never_reaches_into_a_sound(tmp_path: Path) -> None:
    """Also when the sound begins just before the next word."""
    start, end = GAPS[1]
    for early in np.arange(0.01, 0.2, 0.01):
        bang = at(noise(), -20) * ((end - early <= TIMES) & (end > TIMES))
        there = cut(speech(-15) + bang, tmp_path)[1]
        assert there * (end - start) <= end - early - start + 0.011


def test_where_a_word_really_ends(tmp_path: Path) -> None:
    """A speech model can count the silence after a sentence as a part of its last word."""
    file = tmp_path / "sound.wav"
    write_wav(file, speech(-15) + at(noise(0.5), -60))
    (start, end), (after, _) = WORDS[0], WORDS[1]
    too_late = [(start, after - 0.1), *WORDS[1:]]
    silent = [(end + 0.1, after - 0.1), *WORDS[1:]]
    with quiet.Recording(file) as recording:
        assert quiet.spoken_ends(recording, WORDS, [0, 1]) == [end, WORDS[1][1]]
        assert quiet.spoken_ends(recording, too_late, [0])[0] == pytest.approx(end, abs=0.12)
        # Without any sound the word is somewhere else, so nothing is known.
        assert quiet.spoken_ends(recording, silent, [0]) == [after - 0.1]
