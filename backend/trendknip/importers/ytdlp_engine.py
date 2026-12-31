"""Starts and stops the process that runs yt-dlp (see ``ytdlp_worker.py``)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from deno import find_deno_bin

from ..pipeline import ffmpeg
from .windows_job import ProcessGroup

WORKER = Path(__file__).with_name("ytdlp_worker.py")

#: Held while yt-dlp downloads and while it is replaced. This is what allows one
#: download at a time and no update during a download.
in_use = threading.Lock()

#: Held while yt-dlp looks up a pasted link. That may happen during a download, but
#: not while yt-dlp is replaced.
looking_up = threading.Lock()


class WorkerError(RuntimeError):
    """yt-dlp stopped with a reason. ``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str, size: int = 0) -> None:
        super().__init__(message)
        self.code = code
        #: With ``confirm_large``: what is known about the real size.
        self.size = size


#: How long a website may take to tell about a video, before any media is fetched.
DETAILS_TIMEOUT_S = 90


def _command() -> list[str]:
    # -I ignores the user's Python settings and packages. -B adds no files to the
    # signed app folder and to the folders of newer versions, which are checked.
    return [sys.executable, "-I", "-B", "-X", "utf8", str(WORKER)]


async def run_worker(
    action: str,
    folder: Path,
    *,
    library: Path | None = None,
    on_progress: Callable[[float], None] | None = None,
    **request: Any,
) -> dict[str, Any]:
    """Run one action and return its last event.

    Raises :class:`WorkerError` when it fails, and ``TimeoutError`` when there is no
    answer about the video in time. Cancelling the task stops the
    process and everything it started.
    """
    request |= {
        "action": action,
        "folder": str(folder),
        "library": str(library) if library else None,
        "ffmpeg_dir": str(Path(ffmpeg.ffmpeg_path()).parent),
        "deno": find_deno_bin(),
    }
    request.setdefault("website", True)
    process = await asyncio.create_subprocess_exec(
        *_command(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=folder,
        # Deno would ask its makers for a newer version now and then.
        env={**os.environ, "DENO_NO_UPDATE_CHECK": "1"},
        start_new_session=True,
    )
    assert process.stdin and process.stdout
    # Before the request, so before it can start a program of its own.
    with ProcessGroup(process.pid):
        try:
            process.stdin.write(json.dumps(request).encode() + b"\n")
            async with asyncio.timeout(DETAILS_TIMEOUT_S) as limit:
                async for line in process.stdout:
                    limit.reschedule(None)
                    event = json.loads(line)
                    if event["event"] == "progress":
                        if on_progress:
                            on_progress(event["fraction"])
                    elif event["event"] == "error":
                        raise WorkerError(event["code"], event["message"], event["size"])
                    elif event["event"] == "done":
                        return event
            raise WorkerError("download_failed", "yt-dlp stopped without an answer.")
        finally:
            await _end(process)


async def _end(process: asyncio.subprocess.Process) -> None:
    """Stop the process with its children, so no file stays in use."""
    if sys.platform == "win32":
        if process.returncode is None:
            taskkill = Path(os.environ["SYSTEMROOT"], "System32", "taskkill.exe")
            await asyncio.to_thread(
                subprocess.run,
                [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
                capture_output=True,
                check=False,
            )
    else:
        # macOS answers with PermissionError when the whole group has already ended.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    await process.wait()
