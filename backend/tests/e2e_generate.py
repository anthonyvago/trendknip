"""ComfyUI for interface tests: an imitation at a fixed port, a hundred above the backend.

It finishes by itself after a moment. A description with "traag" never ends, and one with
"geheugen" does not fit on the card.
"""

from __future__ import annotations

import os

from fake_comfyui import FakeComfyUI

from trendknip.generate import service


def install() -> None:
    service.POLL_S = 0.4
    port = int(os.environ.get("TRENDKNIP_DEV_PORT", "8737")) + 100
    FakeComfyUI(automatic=True, port=port).__enter__()
