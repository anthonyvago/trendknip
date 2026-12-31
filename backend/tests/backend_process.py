"""Start and talk to the backend as a separate process, the way the desktop shell does."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from trendknip.security import TOKEN_HEADER
from trendknip.server import READY_PREFIX

TOKEN = "process-token-0123456789"

#: Runs the real server with a few functions replaced, see the file itself.
FAULTY_SERVER = str(Path(__file__).with_name("faulty_server.py"))


class Backend:
    def __init__(self, home: Path, *command: str, **environment: str) -> None:
        self.process = subprocess.Popen(
            [sys.executable, *(command or ("-m", "trendknip.server"))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env={**os.environ, "TRENDKNIP_HOME": str(home), **environment},
            start_new_session=sys.platform != "win32",
        )
        assert self.process.stdin and self.process.stdout
        self.process.stdin.write(json.dumps({"token": TOKEN}).encode() + b"\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline().decode()
        assert line.startswith(READY_PREFIX), line
        port = json.loads(line.removeprefix(READY_PREFIX))["port"]
        self.http = httpx.Client(
            base_url=f"http://127.0.0.1:{port}", headers={TOKEN_HEADER: TOKEN}, timeout=30
        )

    def __enter__(self) -> Backend:
        return self

    def __exit__(self, *_: object) -> None:
        self.kill()

    def kill(self) -> None:
        """Like ``kill -9`` or a power cut: no chance to clean up."""
        self.http.close()
        self.process.kill()
        self.process.wait()

    def close(self) -> None:
        """What happens when the user closes the app."""
        self.http.close()
        assert self.process.stdin
        self.process.stdin.close()
        self.process.wait(timeout=10)

    # -- API ---------------------------------------------------------------

    def api(self, method: str, path: str, **options: Any) -> Any:
        response = self.http.request(method, f"/api{path}", **options)
        assert response.is_success, response.text
        return response.json() if response.content else None

    def upload(self, path: Path) -> str:
        with path.open("rb") as handle:
            # The tests add the same small video for every project.
            files = {"file": (path.name, handle)}
            source = self.api("POST", "/sources/upload?again=true", files=files)
        self.api("PUT", f"/sources/{source['id']}/rights", json={"basis": "own"})
        return source["id"]

    def analyse(self, source_id: str) -> str:
        return self.api("POST", "/jobs", json={"source_id": source_id})["id"]

    def wait_for(self, job_id: str, *statuses: str, timeout_s: float = 60) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            job = self.api("GET", f"/jobs/{job_id}")
            if job["status"] in statuses:
                return job
            time.sleep(0.1)
        raise AssertionError(f"The job did not become {statuses}: {job}")
