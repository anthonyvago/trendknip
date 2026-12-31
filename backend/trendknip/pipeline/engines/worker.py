"""Transcribes one recording, in a process of its own (see ``process.py``).

Writes one JSON object per line to stdout: ``language`` when the model is loaded, then
``start`` and ``heard`` for every batch, and at the end ``done``.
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
    audio, model, device, compute_type, batch, language, heard_s = sys.argv[1:]
    listener = Listener(Path(audio), Path(model), device, compute_type)
    language = language or listener.language()
    send("language", language)

    size = int(batch)
    pieces = [piece for piece in listener.pieces if piece[0] >= float(heard_s)]
    for index in range(0, len(pieces), size):
        some = pieces[index : index + size]
        send(
            "start",
            {
                "fraction": some[0][0] / listener.duration_s,
                "until": min(1.0, some[-1][1] / listener.duration_s),
                "speech_s": sum(end - start for start, end in some),
            },
        )
        send("heard", {**asdict(listener.hear(some, language)), "until_s": some[-1][1]})
    send("done")


if __name__ == "__main__":
    main()
