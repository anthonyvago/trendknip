"""Work that ends when the app closes or is replaced (SPECIFICATION.md, 5.5 and chapter 11).

The interface asks this through ``/api/health`` before the app closes and before it installs
an app update. A part of the app that does something the user would have to do again, or that
goes on later, adds its check to ``WORK``.
"""

from __future__ import annotations

from collections.abc import Callable

from . import models, recordings
from .create.maker import maker
from .importers import adding
from .jobs.exports import exports
from .jobs.queue import queue
from .publish.sender import sender
from .updates import ytdlp


def _analysing() -> bool:
    status = queue.status()
    return bool(status.running) or status.waiting > 0


#: Kind of work, as in docs/API.md, and whether it is being done.
WORK: dict[str, Callable[[], bool]] = {
    "import": adding.is_working,
    "create": maker.is_working,
    "analysis": _analysing,
    "export": exports.is_working,
    "voice": recordings.is_working,
    "post": sender.is_working,
    "model_download": models.is_downloading,
    "ytdlp_update": ytdlp.is_working,
}


def current() -> list[str]:
    return [kind for kind, working in WORK.items() if working()]


def is_busy() -> bool:
    return bool(current())
