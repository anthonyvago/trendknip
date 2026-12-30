"""PyPI for the interface tests, so the real updates of yt-dlp need no network."""

from __future__ import annotations

from fake_pypi import FakePyPI, client_for

from trendknip.updates import ytdlp


def install() -> None:
    fake = FakePyPI()
    ytdlp._client = lambda: client_for(fake)
