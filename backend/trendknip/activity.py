"""Work that ends when the app is replaced (SPECIFICATION.md, chapter 11).

The interface asks this through ``/api/health`` before it installs an app update. A part
of the app that does something the user would have to do again adds its check to ``WORK``.
"""

from __future__ import annotations

from collections.abc import Callable

from . import models
from .jobs.exports import exports
from .jobs.queue import queue
from .publish.sender import sender
from .updates import ytdlp


def _analysing() -> bool:
    status = queue.status()
    return status.running_job_id is not None or status.queued > 0


WORK: list[Callable[[], bool]] = [
    _analysing,
    exports.is_working,
    sender.is_working,
    models.is_downloading,
    ytdlp.is_working,
]


def is_busy() -> bool:
    return any(working() for working in WORK)
