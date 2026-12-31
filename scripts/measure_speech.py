"""Compare the processor and the graphics chip: speed, words, and times per word.

    uv run --project backend --with pyarrow==27.0.0 scripts/measure_speech.py [MODEL ...]

Meant for a Mac with Apple Silicon. Start the
task "speech measurement" of .github/workflows/desktop.yml, or run it on your own Mac.
Downloads the models, and speech from two public datasets (CC BY 4.0): English with the
real times of each word, and Dutch. The result is a table in Markdown.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np
import pyarrow.parquet as parquet

from trendknip import models
from trendknip.config import WhisperSettings
from trendknip.pipeline.engines import apple_gpu, faster_whisper
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.transcript import Transcript

WORK = Path(__file__).resolve().parents[1] / "build" / "speech"
RATE = 16_000

#: language -> (address, SHA-256, seconds to use)
SPEECH = {
    "en": (
        "https://huggingface.co/datasets/gilkeyio/librispeech-alignments/resolve/"
        "0daa1eb43dda38ee6ce752e785555380e5628f5c/data/dev_clean-00000-of-00001.parquet",
        "927736928481fe2f05a7fe2582991cacf38b369c63754b0fc179baa6c171deee",
        600,
    ),
    "nl": (
        "https://huggingface.co/datasets/facebook/multilingual_librispeech/resolve/"
        "2e83e61823b4c47dcbcb1980bb88601274127609/dutch/1_hours-00000-of-00001.parquet",
        "1ba5b95170c0452a71580c730104d42fce130ef291922fa5bec8c94abd4b24bb",
        300,
    ),
}

Times = list[tuple[str, float, float]]


def fetch(url: str, sha256: str) -> Path:
    target = WORK / f"{sha256[:16]}.parquet"
    if not target.exists():
        urllib.request.urlretrieve(url, target)
    if hashlib.sha256(target.read_bytes()).hexdigest() != sha256:
        raise SystemExit(f"{url} is not the expected file.")
    return target


def decode(data: bytes) -> np.ndarray:
    command = ["ffmpeg", "-v", "error", "-i", "-", "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"]
    raw = subprocess.run(command, input=data, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<i2")


def make_speech(language: str) -> tuple[Path, float, Times]:
    """Different speakers one after the other, with short and long silences between them."""
    url, sha256, length = SPEECH[language]
    rows = parquet.read_table(fetch(url, sha256)).to_pylist()
    random.Random(1).shuffle(rows)
    parts: list[np.ndarray] = []
    truth: Times = []
    position = 0.0
    for index, row in enumerate(rows):
        if position > length:
            break
        for word in row.get("words") or []:
            if word["word"]:
                truth.append((word["word"], position + word["start"], position + word["end"]))
        silence = np.zeros(int((0.3, 0.8, 3.0)[index % 3] * RATE), dtype="<i2")
        parts += [decode(row["audio"]["bytes"]), silence]
        position += (len(parts[-2]) + len(silence)) / RATE
    path = WORK / f"{language}.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(np.concatenate(parts).tobytes())
    return path, position, truth


def compare(ours: Times, theirs: Times) -> str:
    """Share of the words that match, and how far apart those are, in milliseconds."""

    def plain(words: Times) -> list[str]:
        return [re.sub(r"[^\w']", "", word[0].lower()) for word in words]

    matcher = difflib.SequenceMatcher(None, plain(ours), plain(theirs), autojunk=False)
    pairs = [
        (ours[block.a + i], theirs[block.b + i])
        for block in matcher.get_matching_blocks()
        for i in range(block.size)
    ]
    cells = [f"{len(pairs) / max(1, len(theirs)):.1%}"]
    for column in (1, 2):
        apart = np.array([abs(a[column] - b[column]) * 1000 for a, b in pairs] or [np.nan])
        cells.append(f"{np.median(apart):.0f} / {np.percentile(apart, 95):.0f}")
    return " | ".join(cells)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("TRENDKNIP_HOME", str(WORK / "home"))
    chosen = sys.argv[1:] or ["small", "large-v3-turbo"]
    speech = {language: make_speech(language) for language in SPEECH}

    lines = [
        f"Computer: {platform.machine()}, {os.cpu_count()} cores, {_chip()}",
        "",
        "| Model | Speech | Device | Seconds | Times real time |",
        "|---|---|---|---|---|",
    ]
    accuracy = [
        "",
        "Difference in milliseconds, median / 95th percentile, for the words that match:",
        "",
        "| Model | Speech | Compared | Words that match | Start | End |",
        "|---|---|---|---|---|---|",
    ]
    trials = ["", "The trial of the app:", ""]
    for model in chosen:
        folder = models.ensure(model)
        for language, (audio, length, truth) in speech.items():
            words: dict[str, Times] = {}
            for name, transcribe in {"processor": on_processor, "chip": on_chip}.items():
                started = time.perf_counter()
                try:
                    transcript = transcribe(audio, folder, language)
                except Exception as error:
                    lines.append(f"| {model} | {language} | {name} | failed: {error} | |")
                    continue
                taken = time.perf_counter() - started
                words[name] = [(word.text, word.start, word.end) for word in transcript.words]
                (WORK / f"{model}-{language}-{name}.json").write_text(json.dumps(words[name]))
                lines.append(
                    f"| {model} | {language} | {name} | {taken:.1f} | {length / taken:.1f} |"
                )
                if truth:
                    row = compare(words[name], truth)
                    accuracy.append(f"| {model} | {language} | {name} and the truth | {row} |")
            if len(words) == 2:
                row = compare(words["chip"], words["processor"])
                accuracy.append(f"| {model} | {language} | chip and processor | {row} |")
            trials.append(f"- {model}, {language}: {try_out(audio, folder, language)}")
        print("\n".join([*lines, *accuracy, *trials]), flush=True)

    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text("\n".join([*lines, *accuracy, *trials]) + "\n", encoding="utf-8")


def on_processor(audio: Path, model: Path, language: str) -> Transcript:
    return FasterWhisperEngine().transcribe(
        audio,
        model,
        WhisperSettings(language=language, use_gpu=False),
        on_progress=lambda _: None,
        cancelled=lambda: False,
    )


def on_chip(audio: Path, model: Path, language: str) -> Transcript:
    return apple_gpu.run(audio, model, language, lambda _: None, lambda: False)


def try_out(audio: Path, model: Path, language: str) -> str:
    settings = WhisperSettings(language=language)
    try:
        trial = apple_gpu.compare(
            faster_whisper.load_audio(audio), model, settings, lambda: False
        )
    except Exception as error:
        return f"failed: {error}"
    return f"{trial}. Outcome: {trial.outcome if trial else 'too little speech'}."


def _chip() -> str:
    if sys.platform != "darwin":
        return "no graphics chip"
    command = ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"]
    return subprocess.run(command, capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    main()
