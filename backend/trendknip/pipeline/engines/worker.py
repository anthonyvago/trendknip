"""Transcribes one recording, in a process of its own (see ``process.py``).

Writes one JSON object per line to stdout: ``language`` when the model is loaded, then
``start`` and ``heard`` for every piece, and at the end ``done``.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

# The process starts with -I, which leaves out the folder of the app.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from trendknip.pipeline.engines.faster_whisper import Listener  # noqa: E402


def send(name: str, value: Any = True) -> None:
    sys.stdout.write(json.dumps({name: value}) + "\n")
    sys.stdout.flush()


def main() -> None:
    audio, model, device, compute_type, language, until_s = sys.argv[1:]
    listener = Listener(Path(audio), Path(model), device, compute_type)
    language = language or listener.language()
    send("language", language)

    for start, end in listener.pieces:
        if start < float(until_s):
            continue
        send(
            "start",
            {
                "fraction": start / listener.duration_s,
                "until": min(1.0, end / listener.duration_s),
                "speech_s": end - start,
            },
        )
        heard = asdict(listener.hear((start, end), language))
        send("heard", {"words": heard["words"], "segments": heard["segments"], "until_s": end})
    send("done")


if __name__ == "__main__":
    main()
