"""Run the installation test with a Linux development build.

Called by scripts/test_shell_linux.sh, which provides the display. Linux has no
installer, so this copies the parts together the way an installation looks. It
tests the shell and smoke_installed.py itself, not the installers.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import signal
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from smoke_installed import (
    READY_TIMEOUT_S,
    Platform,
    Smoke,
    SmokeFailure,
    check,
    run,
    step,
    test_installation,
    wait_until,
)

#: The last of RESTART_PAUSES in backend.rs.
LONGEST_PAUSE_S = 10


class LinuxDevelopmentBuild(Platform):
    @property
    def program(self) -> Path:
        return self.folder / "bin/trendknip"

    @property
    def resources(self) -> Path:
        return self.folder / "lib/TrendKnip/resources"

    @property
    def site_packages(self) -> Path:
        return self.resources / "python/lib/python3.12/site-packages"

    @property
    def user_data(self) -> Path:
        return self.folder.parent / "user-data"

    def install(self) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)
        self.program.parent.mkdir(parents=True)
        self.resources.mkdir(parents=True)
        shutil.copy(self.installer, self.program)
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(
            ROOT / "backend/trendknip", self.resources / "backend/trendknip", ignore=ignore
        )
        run("cp", "-a", "--reflink=auto", ROOT / "backend/.venv", self.resources / "python")
        (self.resources / "ffmpeg").mkdir()
        for name in ("ffmpeg", "ffprobe"):
            found = shutil.which(name)
            if found:
                (self.resources / "ffmpeg" / name).symlink_to(found)

    def uninstall(self) -> None:
        shutil.rmtree(self.folder)

    def ask_to_quit(self, pid: int) -> None:
        windows = [line.split(None, 4) for line in run("wmctrl", "-l", "-p").splitlines()]
        for window, _, owner, *_ in windows:
            if int(owner) == pid:
                run("wmctrl", "-i", "-c", window)

    def verify(self) -> None:
        """A development build has no licence texts to check."""

    def all_processes(self) -> list[tuple[int, str]]:
        lines = run("ps", "-axww", "-o", "pid=,args=").splitlines()
        parts = (line.strip().split(None, 1) for line in lines)
        return [(int(part[0]), part[1]) for part in parts if len(part) == 2]


def check_restarts(platform: Platform, home: Path) -> None:
    """A backend that crashes comes back twice, and then waits for the user (backend.rs)."""
    smoke = Smoke(platform, home)
    platform.install()

    def ready() -> int:
        return smoke.log_text().count("ready.")

    def backends() -> list[int]:
        assert smoke.app
        return [pid for pid, _ in platform.processes() if pid != smoke.app.pid]

    def crash() -> None:
        for pid in backends():
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)

    try:
        smoke.start()
        for attempt in ("first", "second"):
            step(f"Crashing the backend for the {attempt} time")
            before = ready()
            crash()
            check(
                wait_until(lambda before=before: ready() > before, READY_TIMEOUT_S),
                "The backend did not come back.",
            )
        step("Crashing the backend for the last time")
        crash()
        time.sleep(LONGEST_PAUSE_S + 3)
        check(not backends(), "The app keeps starting a backend that crashes.")
        smoke.quit()
    finally:
        smoke.clean_up()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("program", type=Path)
    program = parser.parse_args().program.resolve()
    with tempfile.TemporaryDirectory(prefix="trendknip-install-") as folder:
        root = Path(folder).resolve()
        platform = LinuxDevelopmentBuild(program, root / "app")
        try:
            check_restarts(platform, root / "home")
        except SmokeFailure as error:
            print(f"\nFAILED: {error}", file=sys.stderr)
            return 1
        return test_installation(platform)


if __name__ == "__main__":
    sys.exit(main())
