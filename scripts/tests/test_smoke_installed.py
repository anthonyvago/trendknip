"""The installation test must notice what it is there for.

Uses a small shell script as the app. The real flow runs in test_shell_linux.sh.
"""

import contextlib
import io
import os
import shutil
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import smoke_installed

APP = """#!/bin/sh
trap 'exit 0' TERM
mkdir -p "$TRENDKNIP_HOME/logs"
touch "$TRENDKNIP_HOME/trendknip.db"
echo "INFO TrendKnip backend 0.1.0 ready." >> "$TRENDKNIP_HOME/logs/backend.log"
while :; do sleep 0.05; done
"""


class FakePlatform(smoke_installed.Platform):
    app_text = APP
    has_backend = False
    license_files = smoke_installed.LICENSE_FILES
    program = property(lambda self: self.folder / "app")
    resources = property(lambda self: self.folder / "resources")
    site_packages = property(lambda self: self.folder / "site-packages")
    user_data = property(lambda self: self.folder.parent / "data")

    def install(self):
        shutil.rmtree(self.folder, ignore_errors=True)
        (self.resources / "backend/trendknip").mkdir(parents=True)
        self.site_packages.mkdir()
        (self.resources / "licenses").mkdir()
        for name in self.license_files:
            (self.resources / "licenses" / name).touch()
        self.program.write_text(self.app_text)
        self.program.chmod(0o755)

    def uninstall(self):
        shutil.rmtree(self.folder)

    def ask_to_quit(self, pid):
        os.kill(pid, signal.SIGTERM)

    def all_processes(self):
        # The interpreter of the script is outside the folder, so read the arguments.
        found = []
        for entry in Path("/proc").glob("[0-9]*/cmdline"):
            with contextlib.suppress(OSError):
                arguments = entry.read_bytes().decode(errors="replace").split("\0")
                if str(self.program) in arguments:
                    found += [(int(entry.parent.name), str(self.program))] * 2
        return found


class KeepsOldFiles(FakePlatform):
    def install(self):
        if not self.folder.exists():
            super().install()


class RemovesUserData(FakePlatform):
    def uninstall(self):
        super().uninstall()
        shutil.rmtree(self.user_data)


class LeavesFolder(FakePlatform):
    def uninstall(self):
        self.program.unlink()


class LeavesProcess(FakePlatform):
    def all_processes(self):
        return [*super().all_processes(), (1, str(self.folder / "python/bin/python3"))]


class WritesInFolder(FakePlatform):
    app_text = APP.replace("touch", 'touch "$(dirname "$0")/cache"; touch')


class ForgetsLicense(FakePlatform):
    license_files = smoke_installed.LICENSE_FILES[1:]


class StopsAtOnce(FakePlatform):
    app_text = "#!/bin/sh\nexit 3\n"


class IgnoresQuit(FakePlatform):
    app_text = APP.replace("'exit 0'", "''")


@unittest.skipUnless(sys.platform == "linux", "uses /proc")
class SmokeTest(unittest.TestCase):
    def result(self, platform):
        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(smoke_installed, "QUIT_TIMEOUT_S", 1),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            root = Path(folder).resolve()
            code = smoke_installed.test_installation(platform(root / "setup", root / "app"))
        output.seek(0)
        return code, output.read()

    def test_passes(self):
        code, output = self.result(FakePlatform)
        self.assertEqual(code, 0, output)

    def test_failures_are_noticed(self):
        for platform, message in (
            (KeepsOldFiles, "Old files survived"),
            (RemovesUserData, "removed user data"),
            (LeavesFolder, "still exists after uninstalling"),
            (LeavesProcess, "Still running after closing the app"),
            (WritesInFolder, "installed files changed after using the app"),
            (ForgetsLicense, "LICENSE was not installed"),
            (StopsAtOnce, "stopped during the start, code 3"),
            (IgnoresQuit, "still open"),
        ):
            with self.subTest(platform.__name__):
                code, output = self.result(platform)
                self.assertEqual(code, 1)
                self.assertIn("FAILED: ", output)
                self.assertIn(message, output)


if __name__ == "__main__":
    unittest.main()
