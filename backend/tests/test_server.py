"""The process contract with the desktop shell, tested with a real process."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from trendknip import db, logs, paths
from trendknip.security import TOKEN_HEADER
from trendknip.server import READY_PREFIX, REFUSED_PREFIX

TOKEN = "process-token-0123456789"
#: Quality goal for "backend ready" (SPECIFICATION.md, 13.4).
READY_WITHIN_S = 10


@pytest.fixture
def server(trendknip_home: Path) -> Iterator[subprocess.Popen[bytes]]:
    process = subprocess.Popen(
        [sys.executable, "-m", "trendknip.server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "TRENDKNIP_HOME": str(trendknip_home)},
        start_new_session=sys.platform != "win32",
    )
    yield process
    if process.poll() is None:
        process.kill()
    process.wait()


def _handshake(process: subprocess.Popen[bytes]) -> int:
    assert process.stdin and process.stdout
    process.stdin.write(json.dumps({"token": TOKEN}).encode() + b"\n")
    process.stdin.flush()
    line = process.stdout.readline().decode()
    assert line.startswith(READY_PREFIX), line
    return json.loads(line.removeprefix(READY_PREFIX))["port"]


def test_start_serve_and_stop_with_the_shell(
    server: subprocess.Popen[bytes], trendknip_home: Path
) -> None:
    started = time.monotonic()
    port = _handshake(server)
    assert time.monotonic() - started < READY_WITHIN_S

    url = f"http://127.0.0.1:{port}/api/health"
    assert httpx.get(url).status_code == 401
    assert httpx.get(url, headers={TOKEN_HEADER: TOKEN}).json()["status"] == "ok"

    assert server.stdin
    server.stdin.close()
    server.wait(timeout=8)
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0
    assert TOKEN not in (trendknip_home / "logs" / logs.LOG_NAME).read_text(encoding="utf-8")


def test_refuses_data_of_a_newer_version(
    initialised_db: int, server: subprocess.Popen[bytes]
) -> None:
    paths.backups_dir().mkdir(exist_ok=True)
    backup = paths.backups_dir() / f"trendknip-v{initialised_db}-20260101-120000.db"
    backup.write_bytes(b"")
    with db.connection() as conn:
        conn.execute(f"PRAGMA user_version = {initialised_db + 1}")

    output, _ = server.communicate(json.dumps({"token": TOKEN}).encode() + b"\n", timeout=20)

    (line,) = output.decode().splitlines()
    message = json.loads(line.removeprefix(REFUSED_PREFIX))
    assert message == {"reason": "newer_data", "backup": str(backup)}
    assert server.returncode == 1


@pytest.mark.skipif(sys.platform != "linux", reason="reads the bound address from /proc")
def test_listens_on_loopback_only(server: subprocess.Popen[bytes]) -> None:
    port = _handshake(server)
    listening = [
        line.split()[1]
        for line in Path("/proc/net/tcp").read_text().splitlines()[1:]
        if line.split()[3] == "0A" and line.split()[1].endswith(f":{port:04X}")
    ]
    assert listening == [f"0100007F:{port:04X}"]


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-api03-abcdefghijkl",
        "AIzaSyA1234567890abcdefghijkl",
        "https://x/?key=abcdefgh12345678",
        "Authorization: Bearer abcdefgh12345678",
        '{"api_key": "abcdefgh12345678"}',
    ],
)
def test_keys_are_redacted_from_logs(secret: str) -> None:
    assert "[redacted]" in logs.redact(f"failed for {secret} today")
    assert "12345678" not in logs.redact(secret)
