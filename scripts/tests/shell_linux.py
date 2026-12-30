"""Run the installation test with a Linux development build.

Called by scripts/test_shell_linux.sh, which provides the display. Linux has no
installer, so this copies the parts together the way an installation looks. It
tests the shell and smoke_installed.py itself, not the installers.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from smoke_installed import Platform, run, test_installation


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

    def all_processes(self) -> list[tuple[int, str]]:
        lines = run("ps", "-axww", "-o", "pid=,args=").splitlines()
        parts = (line.strip().split(None, 1) for line in lines)
        return [(int(part[0]), part[1]) for part in parts if len(part) == 2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("program", type=Path)
    program = parser.parse_args().program.resolve()
    with tempfile.TemporaryDirectory(prefix="trendknip-install-") as folder:
        return test_installation(LinuxDevelopmentBuild(program, Path(folder).resolve() / "app"))


if __name__ == "__main__":
    sys.exit(main())
