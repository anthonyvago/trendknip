"""The app and its libraries tell nobody that they are used (SPECIFICATION.md, 13.3).

Two checks that complement each other:

- The real work runs under ``strace``, which sees every connection of the process and its
  children, also from native code, and also when it fails. It does not see reports that
  only go out after a longer time or on another system, and it runs on Linux.
- The installed libraries are searched for known addresses. That also covers code that did
  not run, but not addresses that are unknown or put together while running.
  ``scripts/prepare_runtime.py`` does the same for the macOS and Windows installers.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import numpy as np
import pytest
from drawn_face import draw_face

from trendknip.privacy import SWITCHES

ROOT = Path(__file__).resolve().parents[2]
PROBE = Path(__file__).with_name("privacy_probe.py")


def without_switches(home: Path) -> dict[str, str]:
    """An environment like that of a user: it holds no switch that hides a problem."""
    proxies = {"http_proxy", "https_proxy", "all_proxy"}
    kept = {k: v for k, v in os.environ.items() if k not in SWITCHES and k.lower() not in proxies}
    return {**kept, "HOME": str(home), "XDG_CACHE_HOME": str(home / ".cache")}


@pytest.fixture
def strace() -> str:
    if sys.platform != "linux":  # Git for Windows brings another program of that name.
        pytest.skip("strace only exists on Linux.")
    program = shutil.which("strace")
    if program is None:
        assert "CI" not in os.environ, "This check must run in CI, so install strace there."
        pytest.skip("strace is not installed.")
    return program


def connections(strace: str, log: Path, env: dict[str, str], *command: str) -> list[str]:
    """Run Python and return every attempt to reach another computer or a name server."""
    calls = "trace=connect,sendto,sendmsg,sendmmsg"
    done = subprocess.run(
        [strace, "-f", "-qq", "-e", calls, "-o", str(log), sys.executable, *command],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    return [line for line in log.read_text().splitlines() if "AF_INET" in line]


def test_the_watcher_sees_connections(strace: str, tmp_path: Path) -> None:
    code = "import socket; socket.socket(type=socket.SOCK_DGRAM).connect(('192.0.2.1', 9))"
    assert connections(strace, tmp_path / "log", without_switches(tmp_path), "-c", code)


@pytest.mark.slow
@pytest.mark.models
def test_transcribing_and_framing_contact_nobody(
    strace: str, cached_models: Path, tmp_path: Path
) -> None:
    sound, video = tmp_path / "sound.wav", tmp_path / "video.mp4"
    _make_sound(sound)
    _make_video(video)
    home = tmp_path / "user"
    home.mkdir()
    env = {**without_switches(home), "TRENDKNIP_HOME": str(cached_models.parent)}

    assert connections(strace, tmp_path / "log", env, str(PROBE), str(sound), str(video)) == []
    # ONNX Runtime writes an ID for this computer at once, long before it reports.
    assert [path for path in home.rglob("*") if path.is_file()] == []


def test_the_switches_come_before_the_libraries(tmp_path: Path) -> None:
    code = (
        "import trendknip, os, sys;"
        "assert not {'onnxruntime', 'huggingface_hub', 'faster_whisper'} & set(sys.modules);"
        "print(os.environ['ORT_DISABLE_TELEMETRY'])"
    )
    env = {**without_switches(tmp_path), "ORT_DISABLE_TELEMETRY": "0"}
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert done.stdout.strip() == "1", done.stderr


def test_the_app_does_not_ship_libraries_that_report() -> None:
    installed = sysconfig.get_paths()["purelib"]
    script = ROOT / "scripts" / "find_telemetry.py"
    done = subprocess.run([sys.executable, script, installed], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def _make_sound(path: Path) -> None:
    from trendknip.pipeline import ffmpeg

    if program := shutil.which("espeak-ng"):
        subprocess.run(
            [program, "-w", str(path.with_suffix(".raw.wav")), "Hello there."], check=True
        )
        source = ["-i", str(path.with_suffix(".raw.wav"))]
    else:
        source = ["-f", "lavfi", "-i", "anoisesrc=d=3:a=0.3"]
    ffmpeg.run([*source, "-ar", "16000", "-ac", "1", str(path)])


def _make_video(path: Path) -> None:
    command = ["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24"]
    command += ["-s", "540x540", "-r", "5", "-i", "-", "-pix_fmt", "yuv420p", str(path)]
    frames = np.stack([draw_face()] * 10).tobytes()
    subprocess.run(command, input=frames, check=True)
