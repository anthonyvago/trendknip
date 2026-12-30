"""Transcribe and look for faces, and then wait. ``test_privacy.py`` watches from outside.

Usage: ``python privacy_probe.py SOUND VIDEO``, with the models in ``TRENDKNIP_HOME``.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from trendknip.config import WhisperSettings
from trendknip.errors import JobError
from trendknip.pipeline import transcribe
from trendknip.pipeline.reframe import sample_faces

#: Reports are sent in batches. Without the switch, ONNX Runtime 1.32 makes its first
#: connection after ten seconds.
LISTEN_S = 15

sound, video = Path(sys.argv[1]), Path(sys.argv[2])
started = time.monotonic()
try:
    transcribe.transcribe(
        sound,
        WhisperSettings(model="tiny", language="en"),
        on_progress=lambda *_: None,
        cancelled=lambda: False,
    )
except JobError as exc:
    assert exc.code == "no_speech", exc  # noqa: PT017 - the drawing does not speak
assert sample_faces(video, start_s=0, end_s=1, width=540, height=540), "no face was found"
time.sleep(max(0.0, LISTEN_S - (time.monotonic() - started)))
