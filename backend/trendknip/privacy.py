"""Turn off usage reports of the libraries the app ships (SPECIFICATION.md, 13.3).

Some libraries report to their makers unless told not to. They read these switches when
they load, so ``trendknip/__init__.py`` sets them before anything else is imported. That
covers every way to start: the app, ``--dev``, tests, and child processes.

``scripts/find_telemetry.py`` and ``tests/test_privacy.py`` check that nothing is missing.
"""

from __future__ import annotations

import os
from typing import Any

SWITCHES = {
    # ONNX Runtime reports to Microsoft, and keeps a device ID in the user's home folder.
    "ORT_DISABLE_TELEMETRY": "1",
    # faster-whisper brings the client for Hugging Face. The app fetches its own models.
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "HF_HUB_OFFLINE": "1",
    # A convention that more and more programs follow.
    "DO_NOT_TRACK": "1",
}


def turn_off_telemetry() -> None:
    os.environ.update(SWITCHES)


def load_onnxruntime() -> Any:
    """Import ONNX Runtime with its reports switched off in the library as well.

    This call is the second lock on the door. On its own it comes too late: by then the
    library has already made a device ID.
    """
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    return onnxruntime
