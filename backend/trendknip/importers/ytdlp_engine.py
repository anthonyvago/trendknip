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

WORKER = Path(__file__).with_name("ytdlp_worker.py")

#: Held while yt-dlp downloads and while it is replaced. This is what allows one
#: download at a time and no update during a download.
in_use = threading.Lock()


class WorkerError(RuntimeError):
    """yt-dlp stopped with a reason. ``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def library() -> Path | None:
    """Folder with a newer yt-dlp. None means the one that comes with the app."""
    return None


def _command() -> list[str]:
    # -I ignores the user's Python settings and packages. It also ignores the
    # variable that keeps the signed app folder free of bytecode, hence -B.
    flags = ["-I", "-X", "utf8"] + (["-B"] if sys.dont_write_bytecode else [])
    return [sys.executable, *flags, str(WORKER)]


async def run_worker(
    action: str,
    folder: Path,
    *,
    library: Path | None = None,
    on_progress: Callable[[float], None] | None = None,
    **request: Any,
) -> dict[str, Any]:
    """Run one action and return its last event.

    Raises :class:`WorkerError` when it fails. Cancelling the task stops the
    process and everything it started.
    """
    request |= {
        "action": action,
        "folder": str(folder),
        "library": str(library) if library else None,
        "ffmpeg_dir": str(Path(ffmpeg.ffmpeg_path()).parent),
        "deno": find_deno_bin(),
    }
    process = await asyncio.create_subprocess_exec(
        *_command(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=folder,
        start_new_session=True,
    )
    assert process.stdin and process.stdout
    try:
        process.stdin.write(json.dumps(request).encode() + b"\n")
        async for line in process.stdout:
            event = json.loads(line)
            if event["event"] == "progress":
                if on_progress:
                    on_progress(event["fraction"])
            elif event["event"] == "error":
                raise WorkerError(event["code"], event["message"])
            else:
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
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    await process.wait()
