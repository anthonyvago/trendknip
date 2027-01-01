"""Guesses how an English word sounds from its letters.

The very small network of PeterReid/graphemes_to_phonemes_en_us (Apache-2.0), which comes with
the voices of Kitten. It was made for torch; this is the same sum in numpy, because torch alone
is larger than the whole app.
"""

from __future__ import annotations

import json
from functools import lru_cache
from math import erf, sqrt
from pathlib import Path

import numpy as np

_START, _END = 1, 2


def read_tensors(file: Path) -> dict[str, np.ndarray]:
    """A safetensors file: the length of its header, the header, and then plain numbers."""
    raw = file.read_bytes()
    size = int.from_bytes(raw[:8], "little")
    header = json.loads(raw[8 : 8 + size])
    found = {}
    for name, part in header.items():
        if name == "__metadata__":
            continue
        if part["dtype"] != "F32":
            raise ValueError("Only plain numbers are expected here.")
        first, last = part["data_offsets"]
        numbers = np.frombuffer(raw[8 + size + first : 8 + size + last], dtype="<f4")
        found[name] = numbers.reshape(part["shape"])
    return found


_gelu_erf = np.vectorize(erf, otypes=[np.float32])


def _gelu(x: np.ndarray) -> np.ndarray:
    return 0.5 * x * (1 + _gelu_erf(x / sqrt(2)))


class Speller:
    def __init__(self, folder: Path) -> None:
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self._tensors = read_tensors(folder / "model.safetensors")
        self._letters = {c: i for i, c in enumerate(config["grapheme_chars"]) if i > 3}
        self._sounds = dict(enumerate(config["phoneme_chars"]))
        self._longest = int(config["max_position_embeddings"])
        self._width = int(config["d_model"])
        self.__call__ = lru_cache(maxsize=2000)(self._say)  # type: ignore[method-assign]

    def __call__(self, word: str) -> str:
        return self._say(word)

    def _say(self, word: str) -> str:
        known = [self._letters[c] for c in word if c in self._letters]
        step = self._longest - 2
        parts = [known[i : i + step] for i in range(0, len(known), step)]
        return "".join(self._part(part) for part in parts)

    def _part(self, letters: list[int]) -> str:
        memory = self._encode(np.array([_START, *letters, _END]))
        said = [_START]
        while len(said) < self._longest:
            best = int(self._decode(np.array(said), memory)[-1].argmax())
            if best == _END:
                break
            said.append(best)
        return "".join(self._sounds[i] for i in said[1:] if i > 3)

    def _dense(self, name: str, x: np.ndarray) -> np.ndarray:
        weight = self._tensors[f"{name}.weight"]
        return np.asarray(x @ weight.T + self._tensors[f"{name}.bias"])

    def _norm(self, name: str, x: np.ndarray) -> np.ndarray:
        centred = x - x.mean(-1, keepdims=True)
        spread = np.sqrt((centred**2).mean(-1, keepdims=True) + 1e-5)
        weight, bias = self._tensors[f"{name}.weight"], self._tensors[f"{name}.bias"]
        return np.asarray(centred / spread * weight + bias)

    def _embed(self, side: str, ids: np.ndarray) -> np.ndarray:
        places = self._tensors[f"model.{side}.embed_positions.weight"]
        x = self._tensors["model.shared.weight"][ids] + places[2 : 2 + len(ids)]
        return self._norm(f"model.{side}.layernorm_embedding", x)

    def _attend(
        self, name: str, x: np.ndarray, to: np.ndarray, *, only_before: bool = False
    ) -> np.ndarray:
        query = self._dense(f"{name}.q_proj", x)
        scores = query @ self._dense(f"{name}.k_proj", to).T / sqrt(self._width)
        if only_before:
            scores = np.where(np.tri(len(x), len(to), dtype=bool), scores, -np.inf)
        share = np.exp(scores - scores.max(-1, keepdims=True))
        share /= share.sum(-1, keepdims=True)
        return self._dense(f"{name}.out_proj", share @ self._dense(f"{name}.v_proj", to))

    def _feed(self, name: str, x: np.ndarray) -> np.ndarray:
        inner = self._dense(f"{name}.fc2", _gelu(self._dense(f"{name}.fc1", x)))
        return self._norm(f"{name}.final_layer_norm", x + inner)

    def _encode(self, ids: np.ndarray) -> np.ndarray:
        name = "model.encoder.layers.0"
        x = self._embed("encoder", ids)
        x = self._norm(f"{name}.self_attn_layer_norm", x + self._attend(f"{name}.self_attn", x, x))
        return self._feed(name, x)

    def _decode(self, ids: np.ndarray, memory: np.ndarray) -> np.ndarray:
        name = "model.decoder.layers.0"
        x = self._embed("decoder", ids)
        own = self._attend(f"{name}.self_attn", x, x, only_before=True)
        x = self._norm(f"{name}.self_attn_layer_norm", x + own)
        other = self._attend(f"{name}.encoder_attn", x, memory)
        x = self._norm(f"{name}.encoder_attn_layer_norm", x + other)
        x = self._feed(name, x)
        scores = x @ self._tensors["model.shared.weight"].T
        return np.asarray(scores + self._tensors["final_logits_bias"][0])
