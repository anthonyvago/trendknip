"""Let a computer voice read the texts of ``moment_set.py``, and write down what speech
recognition hears. Takes about an hour, so the result is kept in ``moments/spoken.json``.

Usage: ``python speak_moments.py FOLDER_WITH_THE_MODEL_SMALL``. Needs espeak-ng. Texts that
are in the file already are skipped, so it can go on later.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from moment_set import FOLDER, SETS

from trendknip.config import WhisperSettings
from trendknip.pipeline import ffmpeg, prepare
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine

RATE = 22_050  # of espeak-ng
#: The voice pauses after a sentence by itself, so less than in the written texts.
PAUSES = {"|": 0.9, "/": 0.35}
RESULT = FOLDER / "spoken.json"


def speak(text: str, language: str, folder: Path) -> Path:
    voice = {"nl": "nl", "en": "en-us"}[language]
    parts = []
    for piece in re.split(r"([|/])", re.sub(r"<<|>>|<|>", " ", text)):
        if piece in PAUSES:
            parts.append(np.zeros(int(PAUSES[piece] * RATE), dtype="<i2"))
        elif words := " ".join(piece.split()):
            part = folder / "part.wav"
            subprocess.run(
                ["espeak-ng", "-v", voice, "-s", "155", "-w", str(part), words], check=True
            )
            with wave.open(str(part)) as sound:
                parts.append(np.frombuffer(sound.readframes(sound.getnframes()), dtype="<i2"))
    whole = folder / "whole.wav"
    with wave.open(str(whole), "wb") as sound:
        sound.setparams((1, 2, RATE, 0, "NONE", ""))
        sound.writeframes(np.concatenate(parts).tobytes())
    target = folder / "speech.wav"
    ffmpeg.run(["-i", str(whole), "-ar", "16000", "-ac", "1", str(target)])
    return target


def main() -> None:
    model = Path(sys.argv[1])
    heard = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() else {}
    for name in SETS:
        blocks = (FOLDER / f"{name}.txt").read_text(encoding="utf-8").split("== ")[1:]
        for title, text in (block.split("\n", 1) for block in blocks):
            if f"{name}/{title}" in heard:
                continue
            language = title[:2]
            with tempfile.TemporaryDirectory() as folder:
                sound = speak(text, language, Path(folder))
                transcript = FasterWhisperEngine().transcribe(
                    sound,
                    model,
                    WhisperSettings(language=language, use_gpu=False),
                    on_progress=lambda _: None,
                    cancelled=lambda: False,
                )
                duration_s = ffmpeg.probe(sound).duration_s
                silences = prepare.detect_silences(sound, duration_s=duration_s)
            heard[f"{name}/{title}"] = {
                "words": [[w.text, round(w.start, 2), round(w.end, 2)] for w in transcript.words],
                "silences": [[round(s.start, 2), round(s.end, 2)] for s in silences],
            }
            lines = (
                f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}"
                for key, value in heard.items()
            )
            RESULT.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
