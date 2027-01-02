"""Process entry point, started by the desktop shell.

Protocol with the shell:

1. The shell writes one JSON line to stdin: ``{"token": "..."}``. An argument or
   environment variable would be readable by other programs of the same user.
2. The server binds a free port on 127.0.0.1 and prints
   ``TRENDKNIP_READY {"port": 12345}`` once it accepts requests.
   When the data belongs to a newer version of the app, it prints
   ``TRENDKNIP_REFUSED {"reason": "newer_data", "backup": "/path" or null}`` instead
   and stops. Starting again would not help.
3. The shell keeps stdin open. When it closes, for whatever reason, the server
   stops. That way a crashed shell never leaves a backend behind.

``--dev`` skips the protocol and serves with a fixed port and token, for use with
``npm run dev``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import socket
import sys
import threading

import uvicorn

from . import db, logs
from .app import create_app
from .create.maker import maker
from .create.readings import readings
from .create.voices.fetching import fetcher
from .jobs.queue import queue
from .security import APP_ORIGINS, Security

log = logging.getLogger(__name__)

READY_PREFIX = "TRENDKNIP_READY"
REFUSED_PREFIX = "TRENDKNIP_REFUSED"
DEV_PORT = int(os.environ.get("TRENDKNIP_DEV_PORT", "8737"))
DEV_UI_PORT = os.environ.get("TRENDKNIP_DEV_UI_PORT", "1420")
DEV_TOKEN = "dev-token-not-secret"  # noqa: S105 - only used with --dev
DEV_ORIGINS = (f"http://127.0.0.1:{DEV_UI_PORT}", f"http://localhost:{DEV_UI_PORT}")

#: Open event streams never finish by themselves, so stop waiting for them.
GRACEFUL_SHUTDOWN_S = 2


def _tell_shell(prefix: str, message: dict[str, object]) -> None:
    sys.stdout.write(f"{prefix} {json.dumps(message)}\n")
    sys.stdout.flush()


class _Server(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, port: int) -> None:
        super().__init__(config)
        self._port = port

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if self.started:
            _tell_shell(READY_PREFIX, {"port": self._port})
            # Last, because a job can take the process down. See JobQueue.start.
            await queue.start()
            await asyncio.to_thread(maker.start)
            readings.start()
            fetcher.start()


def _bind(port: int) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform != "win32":
        # On Windows this option would let another program share the port.
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    return listener


def _stop_when_stdin_closes(server: uvicorn.Server) -> None:
    def watch() -> None:
        while sys.stdin.buffer.read(1):
            pass
        log.info("The app closed; stopping.")
        server.should_exit = True

    threading.Thread(target=watch, name="stdin-watch", daemon=True).start()


def _exit_now(code: int) -> None:
    """Leave without waiting for worker threads, taking child processes along.

    A transcription or render cannot be interrupted politely. Stage results are
    files on disk, so the next start resumes the job.
    """
    logging.shutdown()
    if sys.platform != "win32" and os.getpgrp() == os.getpid():
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.killpg(os.getpgrp(), signal.SIGTERM)
    # On Windows the shell's job object ends any remaining child process.
    os._exit(code)


def main() -> None:
    parser = argparse.ArgumentParser(prog="trendknip.server")
    parser.add_argument("--dev", action="store_true", help="fixed port and token for development")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    origins: tuple[str, ...]
    if args.dev:
        token, origins, port = DEV_TOKEN, (*APP_ORIGINS, *DEV_ORIGINS), args.port or DEV_PORT
    else:
        token, origins, port = json.loads(sys.stdin.buffer.readline())["token"], APP_ORIGINS, 0

    logs.configure()
    try:
        db.init()
    except db.NewerDataError as error:
        log.error("%s", error)
        backup = db.last_usable_backup()
        message: dict[str, object] = {
            "reason": "newer_data",
            "backup": str(backup) if backup else None,
        }
        _tell_shell(REFUSED_PREFIX, message)
        _exit_now(1)
    except Exception:
        log.exception("The database could not be opened.")
        _exit_now(1)
    listener = _bind(port)
    server = _Server(
        uvicorn.Config(
            create_app(Security(token, origins), start_jobs=False),
            log_config=None,
            access_log=False,
            timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S,
        ),
        listener.getsockname()[1],
    )
    if not args.dev:
        _stop_when_stdin_closes(server)

    try:
        server.run(sockets=[listener])
    except Exception:
        log.exception("The server stopped unexpectedly.")
        _exit_now(1)
    _exit_now(0 if server.started else 1)


if __name__ == "__main__":
    main()
