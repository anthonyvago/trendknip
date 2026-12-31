"""Downloads for the interface tests: the real importer with an imitation of yt-dlp.

Every video of the feed in ``fake_youtube.py`` can be downloaded, except those below.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import fake_youtube

from trendknip import paths
from trendknip.importers import refusals
from trendknip.jobs import lanes
from trendknip.updates import ytdlp

#: Title in the feed -> the id in ``fake_ytdlp`` that it behaves like.
ROLES = {
    "How lighthouses still guide ships at night": "bot-check-1",
    "Interview met een vuurtorenwachter": "slow-video1",
    "Brood bakken met zuurdesem, stap voor stap uitgelegd voor beginners thuis": "large-video",
}

#: The large downloads must fit, also on a computer with a nearly full disk.
FREE_BYTES = 500 * 10**9


def install() -> None:
    # A test with a refusal must not keep the next one waiting for minutes.
    lanes.DOWNLOAD_PAUSE_S = refusals.PAUSE_S = 0.0
    library = Path(__file__).parent / "fake_ytdlp"
    ytdlp.library = lambda: library  # type: ignore[assignment]
    # The process that runs yt-dlp inherits these.
    os.environ["FAKE_YTDLP_AS"] = json.dumps(
        {fake_youtube.video_id(f"{title} 1"): role for title, role in ROLES.items()}
    )
    os.environ["FAKE_FREE_BYTES"] = str(FREE_BYTES)
    shutil.disk_usage = lambda _path: shutil._ntuple_diskusage(  # type: ignore[attr-defined]
        FREE_BYTES, 0, FREE_BYTES
    )
    os.environ["FAKE_YTDLP_VIDEO"] = str(paths.root() / "e2e" / "video.mp4")
