"""Runs faster-whisper on the graphics chip, in a process of its own (see ``apple_gpu.py``).

Writes one JSON object per line to stdout: ``{"ready": true}`` when the model is loaded,
``{"progress": 0..1}`` now and then, and at the end ``{"transcript": {...}}``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# The process starts with -I, which leaves out the folder of the app.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from trendknip.pipeline.engines import faster_whisper  # noqa: E402


def send(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def main() -> None:
    audio, model, language, device, compute_type = sys.argv[1:]
    transcript = faster_whisper.run(
        Path(audio),
        Path(model),
        language,
        device,
        compute_type,
        on_progress=lambda fraction: send({"progress": fraction}),
        # To cancel, the app ends this process.
        cancelled=lambda: False,
        on_ready=lambda: send({"ready": True}),
    )
    send({"transcript": transcript.to_dict()})


if __name__ == "__main__":
    main()
