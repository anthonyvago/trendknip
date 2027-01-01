"""Tell a real pause from a soft sound, whatever the volume of the recording.

A fixed volume does not work: in a soft recording laughter is quieter than the silence
in a loud one. So everything is compared with the speech and with the background noise
of the recording itself. A stretch is quiet when it is far below the speech, about as soft
as the background elsewhere, and without tones. In a real room somebody breathes in, or a
chair creaks. One such sound may be in it. Laughter goes up and down several times, and
music has tones or a rhythm. When in doubt, it is not quiet.

The limits were chosen with the generated sounds of ``tests/test_quiet.py`` and with
recordings of real rooms (SPECIFICATION.md, 8.4).
"""

from __future__ import annotations

import wave
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np

FRAME_S = 0.05
HOP_S = 0.01

#: Rumble below this is not something anybody hears. It fades out between the two.
RUMBLE_HZ = (60, 100)

#: In dB. How far under the speech a pause has to be.
BELOW_SPEECH = 20
#: How much louder than the background of the recording it may be.
ABOVE_BACKGROUND = 10
#: How much its volume may go up and down. More is a sound of its own.
STEADY = 12
#: The same next to a sound that is not just breathing, such as the rest after a laugh.
STEADY_NEXT_TO_SOUND = 6

#: A click or a creak: shorter than any word, so it may be louder.
CLICK_S = 0.1
#: A longer sound, such as breathing in, has to be this far below the speech.
BREATH_BELOW_SPEECH = 24
BREATH_S = 0.15
#: How many sounds there may be, per second, and which part of the time. One is always fine.
SOUNDS_PER_S = 1.0
SOUNDS_SHARE = 0.4
#: Below these levels nobody hears anything: absolute, and compared with the speech.
INAUDIBLE = -75
INAUDIBLE_BELOW_SPEECH = 50

#: The part of the power that may be in tones. A fan whistles a little.
TONES = 0.25
#: How far a tone stands out from the frequencies around it, in dB.
TONE_PEAK = 12
#: Hum of the mains: these frequencies and their multiples are not music.
MAINS_HZ = (50, 60)

#: A shorter silence only counts from word to word. Next to a sound it is a rest in it,
#: such as between two bursts of laughter.
REST_S = 1.0
#: How far from the word it may begin or end: words fade, and people breathe in.
NEAR_WORD_S = 0.4

#: A word with at least this much silence at its end is over before that. Speech models let
#: the last word of a sentence last far into the silence after it, sometimes a second.
SILENT_END_S = 0.3

#: No clip has a longer pause, and longer parts take too much memory.
LONGEST_S = 120

#: Samples. Other sizes than multiples of a round number make the transform many times slower.
FFT_STEP = 800

#: Words to measure the volume of the speech with, spread over the recording.
SAMPLED_WORDS = 300

#: Of a WAV file, before the sound.
HEADER_BYTES = 44

Span = tuple[float, float]


class Recording:
    """A mono WAV file of 16 bits, read in parts: hours of sound do not fit in memory."""

    def __init__(self, path: Path) -> None:
        self._file = wave.open(str(path))  # noqa: SIM115 - closed in __exit__
        self.rate = self._file.getframerate()
        if self._file.getnchannels() != 1 or self._file.getsampwidth() != 2:
            self._file.close()
            raise wave.Error("Not a mono file of 16 bits.")
        # A file that was cut off still promises all of its sound.
        there = max(0, path.stat().st_size - HEADER_BYTES) // 2
        self._frames = min(self._file.getnframes(), there)

    @property
    def duration_s(self) -> float:
        return self._frames / self.rate

    def __enter__(self) -> Recording:
        return self

    def __exit__(self, *_: object) -> None:
        self._file.close()

    def read(self, span: Span) -> np.ndarray:
        """The sound between two moments, without rumble."""
        first = min(max(0, round(span[0] * self.rate)), self._frames)
        self._file.setpos(first)
        last = min(round(span[1] * self.rate), self._frames)
        raw = self._file.readframes(max(0, last - first))
        sound = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if not sound.size:
            return sound
        size = -(-sound.size // FFT_STEP) * FFT_STEP
        low, high = RUMBLE_HZ
        spectrum = np.fft.rfft(sound, size)
        spectrum *= np.clip((np.fft.rfftfreq(size, 1 / self.rate) - low) / (high - low), 0, 1)
        return np.fft.irfft(spectrum, size)[: sound.size]

    def volume(self, span: Span, *, frame_s: float = FRAME_S) -> np.ndarray:
        """The volume in dBFS of every frame."""
        sound = self.read(span)
        frame, hop = round(frame_s * self.rate), round(HOP_S * self.rate)
        if sound.size < frame:
            return np.empty(0)
        power = np.concatenate([[0.0], np.cumsum(np.square(sound, dtype=np.float64))])
        starts = np.arange(0, sound.size - frame + 1, hop)
        return 10 * np.log10(np.maximum((power[starts + frame] - power[starts]) / frame, 1e-12))


def find(
    recording: Recording, words: Sequence[Span], gaps: Sequence[Span], *, shortest_s: float
) -> list[list[Span]]:
    """For every gap between words, the stretches in it that are really a pause."""
    speech = _speech(recording, words)
    volumes = [
        recording.volume(gap) if gap[1] - gap[0] <= LONGEST_S else np.empty(0) for gap in gaps
    ]
    floors = [_floor(volume) for volume in volumes if volume.size]
    if not speech.size or not floors:
        return [[] for _ in gaps]

    loud = _loudness(speech)
    inaudible = max(INAUDIBLE, loud - INAUDIBLE_BELOW_SPEECH)
    # The words have quiet moments too. That helps when most gaps hold a sound.
    background = max(inaudible, min(np.percentile(floors, 25), np.percentile(speech, 5)))

    found: list[list[Span]] = []
    for gap, volume in zip(gaps, volumes, strict=True):
        volume = np.maximum(volume, inaudible)
        found.append([])
        for start, end in _quiet_parts(volume, loud, float(background)):
            # The last frame can end a little before the next word.
            at_word = end > (len(volume) - 1.5) * HOP_S + FRAME_S
            span = (gap[0] + start, gap[1] if at_word else gap[0] + end)
            length = round(span[1] - span[0], 6)
            if length < shortest_s or (length < REST_S and not _from_word_to_word(span, gap)):
                continue
            heard = volume[round(start / HOP_S) : round(end / HOP_S)].max() > inaudible
            if not (heard and _has_tones(recording.read(span), recording.rate)):
                found[-1].append(span)
    return found


def silence_limit(recording: Recording, words: Sequence[Span]) -> float | None:
    """The volume below which nobody speaks, also in the shortest rest between words."""
    speech = _speech(recording, words)
    return _loudness(speech) - BELOW_SPEECH if speech.size else None


def spoken_ends(recording: Recording, words: Sequence[Span], asked: Sequence[int]) -> list[float]:
    """Where these words really end. Mostly that is where the speech model says it."""
    limit = silence_limit(recording, words)
    ends = []
    for start, end in (words[index] for index in asked):
        ends.append(end)
        if limit is None or not SILENT_END_S < end - start <= LONGEST_S:
            continue
        heard = np.flatnonzero(recording.volume((start, end)) > limit)
        # In a word without any sound the time is wrong altogether, so it says nothing.
        if heard.size:
            silent_from = start + int(heard[-1]) * HOP_S + FRAME_S
            if end - silent_from >= SILENT_END_S:
                ends[-1] = silent_from
    return ends


def _speech(recording: Recording, words: Sequence[Span]) -> np.ndarray:
    """The volume during the words, for as many as it takes."""
    spoken = [recording.volume(word) for word in words[:: max(1, len(words) // SAMPLED_WORDS)]]
    return np.concatenate(spoken) if spoken else np.empty(0)


def _loudness(speech: np.ndarray) -> float:
    # The vowels, not the rests in the speech.
    return float(np.percentile(speech, 80))


def _floor(volume: np.ndarray) -> float:
    return float(np.percentile(volume, 10))


def _from_word_to_word(span: Span, gap: Span) -> bool:
    return span[0] - gap[0] <= NEAR_WORD_S and gap[1] - span[1] <= NEAR_WORD_S


def _runs(marked: np.ndarray) -> list[tuple[int, int]]:
    """The first frame of every stretch that is marked, and the one after its last."""
    edges = np.flatnonzero(np.diff(np.concatenate([[False], marked, [False]]).astype(np.int8)))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def _quiet_parts(volume: np.ndarray, loud: float, background: float) -> Iterator[Span]:
    """Where nothing is heard but the room, in seconds from the start of the gap."""
    soft = volume <= loud - BELOW_SPEECH
    for first, after in _runs(~soft):
        inside = first > 0 and after < volume.size
        if inside and (after - first) * HOP_S <= CLICK_S:
            soft[first:after] = True
    for first, after in _runs(soft):
        part = volume[first:after]
        floor = _floor(part)
        if floor > background + ABOVE_BACKGROUND:
            continue  # steady, but not the room: applause, for example
        rests = [(0, part.size)]
        if not _is_only_room(part, floor, loud):
            rests = _runs(part <= floor + STEADY_NEXT_TO_SOUND)
        for start, end in rests:
            yield (first + start) * HOP_S, (first + end - 1) * HOP_S + FRAME_S


def _is_only_room(part: np.ndarray, floor: float, loud: float) -> bool:
    sounds = _runs(part > floor + STEADY)
    for first, after in sounds:
        is_long = (after - first) * HOP_S > BREATH_S
        if is_long and part[first:after].max() > loud - BREATH_BELOW_SPEECH:
            return False
    # What fades at the words next to it does not count.
    inside = [(first, after) for first, after in sounds if first > 0 and after < part.size]
    length = part.size * HOP_S
    busy = sum(after - first for first, after in inside) * HOP_S
    return len(inside) <= max(1.0, SOUNDS_PER_S * length) and busy <= SOUNDS_SHARE * length


def _has_tones(sound: np.ndarray, rate: int) -> bool:
    size = min(sound.size, rate) // FFT_STEP * FFT_STEP
    window = np.hanning(size)
    pieces = [sound[at : at + size] for at in range(0, sound.size - size + 1, max(1, size // 2))]
    power = np.mean([np.abs(np.fft.rfft(piece * window)) ** 2 for piece in pieces], axis=0)
    frequencies = np.fft.rfftfreq(size, 1 / rate)
    audible = frequencies >= RUMBLE_HZ[1]
    power, frequencies = power[audible], frequencies[audible]

    step = rate / size
    around = _surroundings(power, round(60 / step))
    tones = power > around * 10 ** (TONE_PEAK / 10)
    shares = []
    for base in MAINS_HZ:
        away = np.abs(frequencies - base * np.round(frequencies / base))
        shares.append(power[tones & (away > max(2.0, 1.5 * step))].sum())
    return bool(min(shares) > TONES * power.sum())


def _surroundings(power: np.ndarray, width: int) -> np.ndarray:
    """The usual power near every frequency. The median, so a tone itself hardly counts."""
    blocks = power[: power.size // width * width].reshape(-1, width)
    usual = np.median(blocks, axis=1)
    middles = (np.arange(usual.size) + 0.5) * width
    return np.interp(np.arange(power.size), middles, usual)
