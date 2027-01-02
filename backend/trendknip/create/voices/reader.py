"""Reads out in a process of its own, so a fault in a model cannot stop the app.

Started by :mod:`.local` with the name of a set and its folder. Each line on the input is one
text as JSON, and each line on the output is the answer.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import wave
from pathlib import Path

import numpy as np

from .engines import ENGINES


def main() -> None:
    name, folder, threads = sys.argv[2:5]
    # The answers go over the real output. What a library prints may not get in between.
    answers = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    if hasattr(os, "nice"):
        with contextlib.suppress(OSError):
            os.nice(10)
    engine = ENGINES[name](Path(folder), int(threads))
    for line in sys.stdin:
        ask = json.loads(line)
        try:
            said = engine.say(ask["words"], ask["voice"], ask["language"])
            _write(Path(ask["target"]), said.sound, engine.rate)
            answer: dict[str, object] = {"times": said.times}
        except Exception as exc:
            # Without the message, which can hold the text.
            answer = {"error": type(exc).__name__}
        answers.write(json.dumps(answer) + "\n")
        answers.flush()


def _write(target: Path, sound: np.ndarray, rate: int) -> None:
    with wave.open(str(target), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
