"""The three sets of voices that the app downloads, each in the process that reads out.

Only :mod:`.reader` uses this, in a process of its own. Every set gets the words as they are
said, one entry for each written word, and answers with the sound and, when the model knows it,
when each written word is heard.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from ..model import Language
from . import dutch
from .base import Times
from .english import English
from .letters import Speller


@dataclass(frozen=True)
class Said:
    sound: np.ndarray
    times: Times | None = None


class Engine(Protocol):
    rate: int

    def say(self, words: Sequence[str], voice: str, language: Language) -> Said: ...


def _session(file: Path, threads: int) -> Any:
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.log_severity_level = 3
    return onnxruntime.InferenceSession(str(file), options, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def _pokka() -> tuple[Any, Path]:
    """The Rust part of Pokka and its folder with dictionaries.

    Loaded by itself: the Python around it wants packages that the app does not ship, such as
    scipy, and this part needs none of them.
    """
    found = importlib.metadata.distribution("pokka-tts")
    file = next(f for f in found.files or [] if f.name.startswith("_native."))
    path = Path(str(found.locate_file(file)))
    spec = importlib.util.spec_from_file_location("pokka._native", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, path.parent / "frontend" / "assets"


# --------------------------------------------------------------------------
# Kitten
# --------------------------------------------------------------------------

_BREAKS = frozenset(".!?")


class Kitten:
    """Kitten TTS 2 Mini by KittenML (Apache-2.0). It reads sounds, not letters."""

    rate = 24_000
    _LONGEST = 350
    _GAP_S = 0.15
    _END = 10

    def __init__(self, folder: Path, threads: int) -> None:
        self._folder = folder
        vocabulary = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
        self._ids: dict[str, int] = vocabulary
        self._model = _session(folder / "kitten_tts_2_mini.onnx", threads)
        self._voices: dict[str, Any] = {}
        self._english: English | None = None

    def say(self, words: Sequence[str], voice: str, language: Language) -> Said:
        sounds = self._in_english(words) if language == "en" else _in_dutch(words)
        pieces: list[np.ndarray] = []
        spans: dict[int, tuple[float, float]] = {}
        at = 0
        for number, chunk in enumerate(self._chunks(sounds)):
            if number:
                gap = np.zeros(round(self._GAP_S * self.rate), np.float32)
                pieces.append(gap)
                at += len(gap)
            sound, marks = self._chunk(chunk, voice, language, first=not number)
            for word, start, end in marks:
                begin = spans[word][0] if word in spans else (at + start) / self.rate
                spans[word] = (begin, (at + end) / self.rate)
            pieces.append(sound)
            at += len(sound)
        whole = np.concatenate(pieces) if pieces else np.zeros(0, np.float32)
        return Said(whole, [spans.get(number) for number in range(len(words))])

    def _in_english(self, words: Sequence[str]) -> list[tuple[str, int]]:
        if self._english is None:
            native, assets = _pokka()
            self._english = English(
                assets / "en_us.json.gz",
                native.EnPosTagger.from_file(str(assets / "en_pos.bin.gz")),
                self._folder / "g2p" / "cmu_misaki_us.json",
                Speller(self._folder / "g2p" / "g2p_bart_en_us"),
            )
        return [
            (f"{token.sound or ''}{' ' if token.spaced else ''}", token.word)
            for token in self._english(words)
        ]

    def _chunks(self, sounds: list[tuple[str, int]]) -> list[list[tuple[str, int]]]:
        """In one go what fits, and otherwise cut behind a sentence."""
        marks = [(c, word) for sound, word in sounds for c in sound if c in self._ids or c in "()"]
        chunks = []
        while len(marks) > self._LONGEST:
            part = marks[: self._LONGEST]
            spaces = [i for i, (c, _) in enumerate(part) if c == " " and i]
            ends = [i for i in spaces if part[i - 1][0] in _BREAKS]
            cut = (ends or spaces or [self._LONGEST - 1])[-1] + 1
            chunks.append(marks[:cut])
            marks = marks[cut:]
        while marks and marks[-1][0] == " ":
            marks.pop()
        return [*chunks, marks] if marks else chunks

    def _style(self, voice: str, language: Language, length: int) -> np.ndarray:
        if language not in self._voices:
            with np.load(self._folder / f"voices_{language}.npz") as file:
                self._voices[language] = {name: file[name] for name in file.files}
        styles = self._voices[language][voice]
        return np.asarray(styles[min(length - 1, len(styles) - 1)][None], dtype=np.float32)

    def _chunk(
        self, marks: list[tuple[str, int]], voice: str, language: Language, *, first: bool
    ) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
        ids = [0, *(self._ids.get(c, self._ids[","]) for c, _ in marks), self._END, 0]
        sound, lengths = self._model.run(
            None,
            {
                "input_ids": np.array([ids], dtype=np.int64),
                "style": self._style(voice, language, len(ids)),
                "speed": np.array([1.0], dtype=np.float32),
            },
        )
        sound = np.clip(sound.astype(np.float32).reshape(-1), -1, 1)
        lengths = lengths.reshape(-1)
        step = max(1, round(len(sound) / max(1, int(lengths.sum()))))
        lead = 0 if first else max(0, int(lengths[0]) - 1) * step
        trail = max(0, int(lengths[-1]) - 1) * step
        edges = np.concatenate([[0], np.cumsum(lengths)]) * step - lead
        sound = np.ascontiguousarray(sound[lead : max(lead + step, len(sound) - trail)])
        fade = min(120, len(sound) // 8)
        if fade:
            sound[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
            sound[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        said = [
            (word, int(edges[index + 1]), int(edges[index + 2]))
            for index, (c, word) in enumerate(marks)
            if c.isalpha()
        ]
        return sound, said


def _in_dutch(words: Sequence[str]) -> list[tuple[str, int]]:
    sounds = []
    for number, word in enumerate(words):
        for part in re.findall(r"[\w'-]+|[^\w\s]|\s+", word.replace("’", "'")):
            if re.match(r"\w|'\w", part):
                sounds.append((dutch.say(part.strip("'") or part), number))
            elif part.isspace():
                sounds.append((" ", number))
            else:
                sounds.append((part, number))
        if word:
            sounds.append((" ", number))
    return sounds


# --------------------------------------------------------------------------
# Supertonic
# --------------------------------------------------------------------------


class Supertonic:
    """Supertonic 3 by Supertone: the code is MIT, the model OpenRAIL-M. It reads letters.

    After ``supertonic/core.py`` of supertonic 1.3.1 (MIT). Only what one sentence in Dutch or
    English needs is here. See THIRD_PARTY_NOTICES.md.
    """

    rate = 44_100
    _STEPS = 10
    _SPEED = 1.05
    _LONGEST = 280

    def __init__(self, folder: Path, threads: int) -> None:
        self._folder = folder
        models = folder / "onnx"
        config = json.loads((models / "tts.json").read_text(encoding="utf-8"))
        self._letters: list[int] = json.loads(
            (models / "unicode_indexer.json").read_text(encoding="utf-8")
        )
        self.rate = int(config["ae"]["sample_rate"])
        self._compress = int(config["ttl"]["chunk_compress_factor"])
        self._chunk = int(config["ae"]["base_chunk_size"]) * self._compress
        self._width = int(config["ttl"]["latent_dim"]) * self._compress
        self._lengths, self._text, self._steps_of, self._sound = (
            _session(models / f"{name}.onnx", threads)
            for name in ("duration_predictor", "text_encoder", "vector_estimator", "vocoder")
        )
        self._styles: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def _style(self, voice: str) -> tuple[np.ndarray, np.ndarray]:
        if voice not in self._styles:
            file = self._folder / "voice_styles" / f"{voice}.json"
            data = json.loads(file.read_text(encoding="utf-8"))
            self._styles[voice] = tuple(  # type: ignore[assignment]
                np.array(data[part]["data"], dtype=np.float32).reshape(data[part]["dims"])
                for part in ("style_ttl", "style_dp")
            )
        return self._styles[voice]

    def say(self, words: Sequence[str], voice: str, language: Language) -> Said:
        pieces: list[np.ndarray] = []
        for text in _sentences(" ".join(word for word in words if word), self._LONGEST):
            if pieces:
                pieces.append(np.zeros(round(0.2 * self.rate), np.float32))
            pieces.append(self._part(text, voice, language))
        return Said(np.concatenate(pieces) if pieces else np.zeros(0, np.float32))

    def _ids(self, text: str, language: Language) -> np.ndarray:
        text = unicodedata.normalize("NFKD", text)
        for old, new in (("—", "-"), ("–", "-"), ("“", '"'), ("”", '"'), ("’", "'"), ("‘", "'")):
            text = text.replace(old, new)
        text = re.sub(r"\s+", " ", re.sub(r'["()\[\]|/#_*]', " ", text)).strip()
        text = re.sub(r" ([,.!?;:'])", r"\1", text)
        if text and text[-1] not in ".!?;:,'…":
            text += "."
        known = [
            self._letters[ord(c)]
            for c in f"<{language}>{text}</{language}>"
            if ord(c) < len(self._letters)
        ]
        return np.array([[i for i in known if i != -1]], dtype=np.int64)

    def _part(self, text: str, voice: str, language: Language) -> np.ndarray:
        style, pace = self._style(voice)
        ids = self._ids(text, language)
        mask = np.ones((1, 1, ids.shape[1]), dtype=np.float32)
        length, *_ = self._lengths.run(None, {"text_ids": ids, "style_dp": pace, "text_mask": mask})
        seconds = float(np.asarray(length).reshape(-1)[0]) / self._SPEED
        meaning, *_ = self._text.run(None, {"text_ids": ids, "style_ttl": style, "text_mask": mask})
        samples = int(seconds * self.rate)
        size = (samples + self._chunk - 1) // self._chunk
        # The same text gives the same sound each time.
        x = np.random.default_rng(470).standard_normal((1, self._width, size)).astype(np.float32)
        whole = np.ones((1, 1, size), dtype=np.float32)
        total = np.array([self._STEPS], dtype=np.float32)
        for step in range(self._STEPS):
            x, *_ = self._steps_of.run(
                None,
                {
                    "noisy_latent": x,
                    "text_emb": meaning,
                    "style_ttl": style,
                    "text_mask": mask,
                    "latent_mask": whole,
                    "current_step": np.array([step], dtype=np.float32),
                    "total_step": total,
                },
            )
        sound, *_ = self._sound.run(None, {"latent": x})
        return np.asarray(sound, dtype=np.float32).reshape(-1)[:samples]


def _sentences(text: str, longest: int) -> list[str]:
    """Parts of at most this many letters, cut behind a sentence when that is possible."""
    parts: list[str] = []
    for sentence in re.split(r"(?<=[.!?…])\s+", text.strip()):
        words = sentence.split()
        while words:
            part = words.pop(0)
            while words and len(part) + len(words[0]) < longest:
                part += f" {words.pop(0)}"
            if parts and len(parts[-1]) + len(part) < longest:
                parts[-1] += f" {part}"
            else:
                parts.append(part)
    return parts


# --------------------------------------------------------------------------
# Pokka
# --------------------------------------------------------------------------


class Pokka:
    """Pokka 1.1 by Ben Gubler (Apache-2.0), in Rust. It knows when it says each word."""

    rate = 24_000

    def __init__(self, folder: Path, threads: int) -> None:
        info = json.loads(
            (folder / "pokka-q8" / "voices" / "voices.json").read_text(encoding="utf-8")
        )
        self._variety = {voice["id"]: voice["variety"] or None for voice in info["voices"]}
        self._engine = _pokka()[0].PokkaEngine(
            str(folder / "pokka-q8"), backend="cpu", q8_flow=True
        )

    def say(self, words: Sequence[str], voice: str, language: Language) -> Said:
        said = self._part(words, voice, language)
        spoken = [n for n, word in enumerate(words) if any(c.isalnum() for c in word)]
        last = said.times[spoken[-1]] if said.times and spoken else (0.0, 1.0)
        if len(spoken) > 3 and (last is None or last[1] - last[0] < 0.03):
            # It stopped halfway, which a shorter text does not do.
            middle = spoken[len(spoken) // 2]
            first = self.say(words[:middle], voice, language)
            rest = self.say(words[middle:], voice, language)
            after = len(first.sound) / self.rate
            moved = [
                (a + after, b + after) if t else None
                for t in rest.times or []
                for a, b in [t or (0, 0)]
            ]
            return Said(np.concatenate([first.sound, rest.sound]), [*(first.times or []), *moved])
        return said

    def _part(self, words: Sequence[str], voice: str, language: Language) -> Said:
        text, places = "", []
        for word in words:
            text += " " if text and word else ""
            places.append((len(text), len(text) + len(word)))
            text += word
        sound, info = self._engine.generate(
            text, lang=language, voice=voice, variety=self._variety[voice], timestamps=True
        )
        times: Times = []
        for start, end in places:
            inside = [
                (float(w["start_s"]), float(w["end_s"]))
                for w in info.get("words", [])
                if w["char_start"] < end and w["char_end"] > start
            ]
            times.append((inside[0][0], inside[-1][1]) if inside else None)
        return Said(np.asarray(sound, dtype=np.float32).reshape(-1), times)


ENGINES: dict[str, type[Kitten] | type[Supertonic] | type[Pokka]] = {
    "kitten": Kitten,
    "supertonic": Supertonic,
    "pokka": Pokka,
}
