"""Reads a story out: one sound for the whole video, and when every word is said.

Every scene is spoken by itself, so its length sets how long its picture stays. The text is
known, so the captions never hold a word that was heard wrong; the speech recognition only
gives the times, and without it the words are spread over their sentence.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import re
import tempfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from .. import config, files, models
from ..db.models import new_id
from ..errors import JobCancelled, JobError, describe
from ..pipeline import ffmpeg, loudness, prepare, transcribe
from ..pipeline.splice import CHANNELS
from ..pipeline.transcript import Word
from ..recordings import heard_part
from .model import Scene
from .stories import sentences_of
from .voices.base import Times, Voice, VoiceEngine, VoiceError

log = logging.getLogger(__name__)

RATE = loudness.SAMPLE_RATE
FPS = 30
#: Samples per picture. A whole number, so sound and picture never drift apart.
PER_FRAME = RATE // FPS

#: Silence between two scenes, and after the last word: long enough to let the point land,
#: short enough to loop.
BREATH_S, LAST_S = 0.22, 0.6
#: ``without_silence`` leaves this much on both ends together.
_LEFT_S = 0.35

#: How much faster or slower a voice may be made to fit the length. More is audible.
SLOWEST, FASTEST = 0.88, 1.15
#: How far a video may be from the length that was asked.
TOLERANCE = 0.15


@dataclass(frozen=True)
class Spoken:
    sound: Path
    #: In samples of the sound: where each scene starts, and the end of the last one.
    edges: list[int]
    words: list[Word] = field(default_factory=list)
    #: For every scene the number of its first word, and the end.
    first_words: list[int] = field(default_factory=list)
    #: For every scene when its words are heard, or None when the voice does not say.
    times: list[Times | None] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return self.edges[-1] / RATE

    @property
    def frames(self) -> list[int]:
        """How many pictures each scene has."""
        at = [edge // PER_FRAME for edge in self.edges]
        return [b - a for a, b in zip(at, at[1:], strict=False)]


@dataclass(frozen=True)
class SceneSound:
    """One scene without silence around it, and when its words are heard if that is known."""

    sound: np.ndarray
    times: Times | None = None


def sound_file(folder: Path, voice_id: str, text: str) -> Path:
    """Where the sound of a scene is kept, so nothing is made twice.

    The name of the voice is in it, so the clean-up knows whose it is.
    """
    return folder / f"{prefix_of(voice_id)}{_key(voice_id, text)}.flac"


def prefix_of(voice_id: str) -> str:
    return f"voice-{hashlib.sha256(voice_id.encode()).hexdigest()[:8]}-"


def _key(voice_id: str, text: str) -> str:
    return hashlib.sha256(f"{voice_id}\n{text}".encode()).hexdigest()[:24]


def kept_file(folder: Path, voice_id: str, text: str) -> Path | None:
    """What was said before, also by version 0.1, which kept it as it was."""
    for file in (
        sound_file(folder, voice_id, text),
        folder / f"voice-{_key(voice_id, text)}.wav",
    ):
        if file.is_file():
            return file
    return None


def is_said(folder: Path, voice_id: str, texts: Iterable[str]) -> bool:
    return all(kept_file(folder, voice_id, text) for text in texts)


def say_scene(
    engine: VoiceEngine,
    voice: Voice,
    text: str,
    folder: Path,
    cancelled: Callable[[], bool] = lambda: False,
) -> Path:
    """The sound of one text, which is only made when it is not there."""
    if kept := kept_file(folder, voice.id, text):
        return kept
    folder.mkdir(parents=True, exist_ok=True)
    target = sound_file(folder, voice.id, text)
    with tempfile.TemporaryDirectory(dir=folder, prefix="saying-") as work:
        plain = Path(work) / "said.wav"
        times = engine.say(text, voice, plain, cancelled)
        if times is not None:
            files.write_text(target.with_suffix(".json"), json.dumps(times))
        # Without loss, and half the size.
        with files.atomic_path(target) as temporary:
            ffmpeg.run(
                ["-i", str(plain), "-c:a", "flac", "-f", "flac", str(temporary)],
                cancelled=cancelled,
            )
    return target


def say_scenes(
    engine: VoiceEngine,
    voice: Voice,
    scenes: Sequence[Scene],
    folder: Path,
    *,
    on_scene: Callable[[int], None] = lambda _: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> list[SceneSound]:
    """The sound of each scene. What was said before is used again."""
    sounds = []
    for number, scene in enumerate(scenes):
        on_scene(number)
        if cancelled():
            raise ffmpeg.Cancelled("Cancelled.")
        file = say_scene(engine, voice, scene.text, folder, cancelled)
        sound = _load(file, cancelled)
        if len(sound.sound) < 0.1 * RATE:
            file.unlink(missing_ok=True)
            raise VoiceError("The voice said nothing.")
        sounds.append(sound)
    return sounds


def kept_scenes(
    voice_id: str,
    scenes: Sequence[Scene],
    folder: Path,
    *,
    cancelled: Callable[[], bool] = lambda: False,
) -> list[SceneSound]:
    """What a voice said before, without that voice."""
    sounds = []
    for scene in scenes:
        file = kept_file(folder, voice_id, scene.text)
        if file is None:
            raise VoiceError("The story is not read out yet.")
        sounds.append(_load(file, cancelled))
    return sounds


def _load(file: Path, cancelled: Callable[[], bool]) -> SceneSound:
    raw = file.with_name(f"{file.stem}-{new_id()[:4]}.raw")
    try:
        ffmpeg.run(["-i", str(file), *loudness.RAW, str(raw)], cancelled=cancelled)
        whole = np.fromfile(raw, dtype=np.float32).reshape(-1, CHANNELS)
    finally:
        raw.unlink(missing_ok=True)
    part = heard_part(whole)
    start_s = (part.start or 0) / RATE
    times: Times | None = None
    try:
        known = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
        times = [(t[0] - start_s, t[1] - start_s) if t else None for t in known]
    except (OSError, ValueError, TypeError, IndexError):
        pass  # The voice does not say it, so the speech recognition has to.
    return SceneSound(whole[part], times)


def whole_story(
    voice_id: str,
    texts: Sequence[str],
    folder: Path,
    target: Path,
    cancelled: Callable[[], bool] = lambda: False,
) -> None:
    """Everything that a voice said, behind each other, to listen to before choosing it."""
    parts: list[np.ndarray] = []
    for text in texts:
        file = kept_file(folder, voice_id, text)
        if file is None:
            raise VoiceError("The story is not read out yet.")
        parts += [
            _load(file, cancelled).sound,
            np.zeros((round(0.05 * RATE), CHANNELS), np.float32),
        ]
    raw = target.with_name(f"{target.name}.raw")
    raw.write_bytes(np.concatenate(parts).tobytes())
    try:
        # As loud as the video will be, about: one voice is recorded louder than another.
        level = ["-af", "dynaudnorm=f=500:g=31:p=0.7:m=6", "-ac", "1", "-c:a", "aac", "-b:a", "96k"]
        ffmpeg.run([*loudness.RAW, "-i", str(raw), *level, "-f", "mp4", str(target)])
    finally:
        raw.unlink(missing_ok=True)


def natural_length(sounds: Sequence[SceneSound]) -> float:
    """Of the video when nothing is made faster or slower."""
    spoken = sum(len(part.sound) for part in sounds) / RATE - _LEFT_S * len(sounds)
    return spoken + BREATH_S * (len(sounds) - 1) + LAST_S


def pace_for(sounds: Sequence[SceneSound], seconds: float) -> float:
    """How much faster the voice has to be for this length, within what sounds normal."""
    fixed = BREATH_S * (len(sounds) - 1) + LAST_S
    spoken = natural_length(sounds) - fixed
    wanted = max(1.0, seconds - fixed)
    # A little off is not worth touching the voice.
    pace = spoken / wanted
    return 1.0 if abs(pace - 1) < 0.04 else min(FASTEST, max(SLOWEST, pace))


def length_at(sounds: Sequence[SceneSound], pace: float) -> float:
    fixed = BREATH_S * (len(sounds) - 1) + LAST_S
    return (natural_length(sounds) - fixed) / pace + fixed


def is_near(length_s: float, seconds: float) -> bool:
    return abs(length_s - seconds) <= TOLERANCE * seconds


def join(
    sounds: Sequence[SceneSound],
    pace: float,
    folder: Path,
    *,
    under: Callable[[int], np.ndarray] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Spoken:
    """Put the scenes behind each other at -14 LUFS, each a whole number of pictures long.

    ``under`` makes the soft sound below the voice, for a number of samples.
    """
    parts: list[np.ndarray] = []
    edges = [0]
    times: list[Times | None] = []
    for number, (sound, known) in enumerate((part.sound, part.times) for part in sounds):
        start_s = edges[-1] / RATE
        times.append(
            [(start_s + t[0] / pace, start_s + t[1] / pace) if t else None for t in known]
            if known is not None
            else None
        )
        if pace != 1.0:
            sound = _faster(sound, pace, folder, cancelled)
        sound = _faded(sound)
        rest_s = LAST_S if number == len(sounds) - 1 else BREATH_S
        # The silence that ``without_silence`` left counts as part of the breath.
        length = len(sound) + round(max(0.0, rest_s - _LEFT_S) * RATE)
        length = -(-length // PER_FRAME) * PER_FRAME
        parts += [sound, np.zeros((length - len(sound), CHANNELS), np.float32)]
        edges.append(edges[-1] + length)
    whole = np.concatenate(parts)
    if under is not None:
        whole += under(len(whole))
    raw = folder / "sound.raw"
    raw.write_bytes(whole.astype(np.float32).tobytes())
    target = folder / "sound.wav"
    try:
        with files.atomic_path(target) as temporary:
            loudness.level(
                [*loudness.RAW, "-i", str(raw)],
                "[0:a]anull",
                temporary,
                target_lufs=loudness.VOICE_LUFS,
                cancelled=cancelled,
            )
    finally:
        raw.unlink(missing_ok=True)
    return Spoken(target, edges, times=times)


def _faster(
    sound: np.ndarray, pace: float, folder: Path, cancelled: Callable[[], bool]
) -> np.ndarray:
    """At the same pitch."""
    before, after = folder / "slow.raw", folder / "fast.raw"
    before.write_bytes(sound.astype(np.float32).tobytes())
    try:
        tempo = ["-af", f"atempo={pace:.4f}"]
        ffmpeg.run(
            [*loudness.RAW, "-i", str(before), *tempo, *loudness.RAW, str(after)],
            cancelled=cancelled,
        )
        return np.fromfile(after, dtype=np.float32).reshape(-1, CHANNELS)
    finally:
        before.unlink(missing_ok=True)
        after.unlink(missing_ok=True)


def _faded(sound: np.ndarray) -> np.ndarray:
    length = min(len(sound) // 2, round(0.01 * RATE))
    ramp = np.linspace(0, 1, length, dtype=np.float32)[:, None]
    faded = sound.copy()
    faded[:length] *= ramp
    faded[len(faded) - length :] *= ramp[::-1]
    return faded


# --------------------------------------------------------------------------
# When every word is said
# --------------------------------------------------------------------------


def with_words(
    spoken: Spoken, scenes: Sequence[Scene], *, cancelled: Callable[[], bool] = lambda: False
) -> Spoken:
    if len(spoken.times) == len(scenes) and all(times is not None for times in spoken.times):
        return _with_known_words(spoken, scenes)
    words: list[Word] = []
    first_words = [0]
    for scene, start, end in zip(scenes, spoken.edges, spoken.edges[1:], strict=False):
        rest_s = LAST_S if end == spoken.edges[-1] else BREATH_S
        words += spread(scene.text, start / RATE + 0.1, end / RATE - rest_s)
        first_words.append(len(words))
    heard = _listen(spoken.sound, cancelled)
    limits = [
        (spoken.edges[scene] / RATE, spoken.edges[scene + 1] / RATE)
        for scene, (a, b) in enumerate(zip(first_words, first_words[1:], strict=False))
        for _ in range(b - a)
    ]
    return Spoken(spoken.sound, spoken.edges, timed(words, heard, limits), first_words)


def _with_known_words(spoken: Spoken, scenes: Sequence[Scene]) -> Spoken:
    """The voice says when it says each word, which is better than listening to it."""
    words: list[Word] = []
    first_words = [0]
    limits = []
    for scene, times, first, last in zip(
        scenes, spoken.times, spoken.edges, spoken.edges[1:], strict=False
    ):
        low, high = first / RATE, last / RATE
        written = scene.text.split()
        heard = (times or [])[: len(written)]
        known = [t for t in heard if t]
        begin, end = (known[0][0], known[-1][1]) if known else (low + 0.1, high)
        guess = spread(scene.text, max(low, begin), min(high, end))
        for number, word in enumerate(guess):
            # A word that is silent, such as "uur" after "19:30", gets a share of the others.
            t = heard[number] if number < len(heard) else None
            words.append(Word(word.text, *(t or (word.start, word.end))))
        limits += [(low, high)] * len(guess)
        first_words.append(len(words))
    previous = 0.0
    for word, (low, high) in zip(words, limits, strict=True):
        word.start = round(min(max(word.start, previous, low), high), 3)
        word.end = round(min(max(word.end, word.start), high), 3)
        previous = word.end
    return replace(spoken, words=words, first_words=first_words)


def from_recording(
    recording: Path,
    scenes: Sequence[Scene],
    folder: Path,
    *,
    under: Callable[[int], np.ndarray] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Spoken:
    """The user reads the story. Where a scene ends follows from what is heard."""
    whole = join([_load(recording, cancelled)], 1.0, folder, under=under, cancelled=cancelled)
    end_s = whole.duration_s
    text = " ".join(scene.text for scene in scenes)
    guess = spread(text, 0.1, end_s - LAST_S)
    words = timed(guess, _listen(whole.sound, cancelled), [(0.0, end_s)] * len(guess))
    first_words, edges = [0], [0]
    for scene in scenes:
        first_words.append(first_words[-1] + len(scene.text.split()))
    for number in first_words[1:-1]:
        between = (words[number - 1].end + words[number].start) / 2
        frame = max(edges[-1] // PER_FRAME + 1, round(between * FPS))
        edges.append(frame * PER_FRAME)
    edges.append(max(whole.edges[-1], edges[-1] + PER_FRAME))
    return Spoken(whole.sound, edges, words, first_words)


def spread(text: str, start_s: float, end_s: float) -> list[Word]:
    """Give every word its share of the time by its length. A sentence ends with a rest."""
    weights: list[tuple[str, float, float]] = []
    for sentence in sentences_of(text):
        for word in sentence.split():
            rest = 4.0 if word[-1] in ".!?…" else 2.0 if word[-1] in ",;:" else 0.0
            weights.append((word, len(re.sub(r"\W", "", word)) + 1.5, rest))
    if not weights:
        return []
    weights[-1] = (*weights[-1][:2], 0.0)
    unit = max(0.0, end_s - start_s) / sum(length + rest for _, length, rest in weights)
    words, now = [], start_s
    for word, length, rest in weights:
        words.append(Word(word, round(now, 3), round(now + length * unit, 3)))
        now += (length + rest) * unit
    return words


def _listen(sound: Path, cancelled: Callable[[], bool]) -> list[Word]:
    """What the speech recognition hears, when its model is there."""
    settings = config.load().whisper
    if not models.is_installed(settings.model):
        return []
    audio = sound.with_name("listen.wav")
    try:
        prepare.extract_audio(sound, audio, cancelled=cancelled)
        return transcribe.transcribe(
            audio, settings, on_progress=lambda *_: None, cancelled=cancelled
        ).words
    except JobCancelled as exc:
        raise ffmpeg.Cancelled("Cancelled.") from exc
    except JobError as exc:
        log.warning("The times of the words are a guess: %s", describe(exc))
        return []
    finally:
        audio.unlink(missing_ok=True)


def _plain(text: str) -> str:
    return re.sub(r"[^\w]", "", text).casefold()


def timed(
    words: Sequence[Word], heard: Sequence[Word], limits: Sequence[tuple[float, float]]
) -> list[Word]:
    """Take over the times of the words that were heard, and fit the others in between.

    ``limits`` says for each word in which part it has to be: its scene.
    """
    match = difflib.SequenceMatcher(
        None, [_plain(w.text) for w in words], [_plain(w.text) for w in heard], autojunk=False
    )
    known: dict[int, tuple[float, float]] = {}
    for a, b, size in match.get_matching_blocks():
        for step in range(size):
            low, high = limits[a + step]
            said = heard[b + step]
            if low - 0.1 <= said.start and said.end <= high + 0.1 and said.end > said.start:
                known[a + step] = (max(low, said.start), min(high, said.end))
    result = [Word(w.text, *known.get(i, (w.start, w.end))) for i, w in enumerate(words)]
    index = 0
    while index < len(words):
        if index in known:
            index += 1
            continue
        # Neighbours in one scene that were not recognised share the time between the others.
        last = index
        while last < len(words) and last not in known and limits[last] == limits[index]:
            last += 1
        same_scene = index > 0 and limits[index - 1] == limits[index]
        start = result[index - 1].end if same_scene else words[index].start
        in_scene = last < len(words) and limits[last] == limits[index]
        end = known[last][0] if in_scene else words[last - 1].end
        text = " ".join(word.text for word in words[index:last])
        result[index:last] = spread(text, start, max(start, end))
        index = last
    previous = 0.0
    for word in result:
        word.start = round(max(word.start, previous), 3)
        word.end = round(max(word.end, word.start), 3)
        previous = word.start
    return result
