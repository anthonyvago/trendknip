"""Install the finished app, use it, and remove it again (SPECIFICATION.md, 13.5).

    python scripts/smoke_installed.py build/artifacts/TrendKnip_0.1.0_aarch64.dmg
    python scripts/smoke_installed.py build/artifacts/TrendKnip_0.1.0_x64-setup.exe

Checks what phase 1 asks for: starting, quitting, a crash, and installing over an
existing version leave no processes and no old files behind. Runs on the system the
installer is for and needs only the standard library. App data goes to a temporary
folder. Refuses to start when TrendKnip is already installed.
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any

#: Longer than the app itself waits for the backend (backend.rs).
READY_TIMEOUT_S = 120
READY_GOAL_S = 10  # SPECIFICATION.md, 13.4
QUIT_TIMEOUT_S = 30
UNINSTALL_TIMEOUT_S = 120
DATABASE = "trendknip.db"
#: These need no AI, because the app has stories and ads of its own.
STORY_PROMPT = "I want a Roblox video, come up with a story yourself, about 20 seconds"
AD_PROMPT = (
    'Create an ad of about 20 seconds for my bakery called "Sweet Corner", '
    "which bakes fresh bread every morning"
)
VIDEO_TIMEOUT_S = 900
#: Named in THIRD_PARTY_NOTICES.md.
LICENSE_FILES = (
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "FFmpeg-GPL-3.0.txt",
    "FFmpeg-SOURCE.txt",
    "python-packages.txt",
    "npm-packages.txt",
    "rust-crates.txt",
    "rust-standard-library.html",
)
#: Why macOS lets the app record the user's voice.
MICROPHONE_REASON = "NSMicrophoneUsageDescription"
MICROPHONE_RIGHT = "com.apple.security.device.audio-input"


class SmokeFailure(Exception):
    pass


def check(condition: object, message: str) -> None:
    if not condition:
        raise SmokeFailure(message)


def step(message: str) -> None:
    print(f"==> {message}", flush=True)


def wait_until(condition: Callable[[], object], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.25)
    return True


def run(*command: str | Path, timeout: float = 600) -> str:
    """Run a command, and show its output when it fails."""
    result = subprocess.run(
        [str(part) for part in command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        output = (result.stdout + result.stderr).strip()
        raise SmokeFailure(f"{command[0]} ended with code {result.returncode}:\n{output}")
    return result.stdout


class Platform(ABC):
    """What differs between macOS and Windows."""

    #: The Windows installer must be able to replace a running app. On macOS the
    #: Finder refuses that by itself, so there the app is closed first.
    replaces_running_app = False
    #: The imitated apps of the tests have no backend.
    has_backend = True

    def __init__(self, installer: Path, folder: Path) -> None:
        self.installer = installer
        self.folder = folder  # everything the installer creates is in here

    @property
    @abstractmethod
    def program(self) -> Path: ...

    @property
    @abstractmethod
    def resources(self) -> Path: ...

    @property
    @abstractmethod
    def site_packages(self) -> Path: ...

    @property
    @abstractmethod
    def user_data(self) -> Path:
        """The real data folder, which uninstalling must leave alone."""

    @abstractmethod
    def install(self) -> None: ...

    @abstractmethod
    def uninstall(self) -> None: ...

    @abstractmethod
    def ask_to_quit(self, pid: int) -> None:
        """Close the app the way a user does."""

    @abstractmethod
    def all_processes(self) -> list[tuple[int, str]]:
        """Process number and program path (arguments may follow) of all processes."""

    def verify(self) -> None:
        """Extra checks of the installed files."""
        for name in LICENSE_FILES:
            check((self.resources / "licenses" / name).is_file(), f"{name} was not installed.")

    def processes(self) -> list[tuple[int, str]]:
        prefix = str(self.folder).lower() + os.sep
        return [
            (pid, path) for pid, path in self.all_processes() if path.lower().startswith(prefix)
        ]


class MacOS(Platform):
    def __init__(self, installer: Path) -> None:
        super().__init__(installer, Path("/Applications/TrendKnip.app"))

    @property
    def program(self) -> Path:
        info = plistlib.loads((self.folder / "Contents/Info.plist").read_bytes())
        return self.folder / "Contents/MacOS" / str(info["CFBundleExecutable"])

    @property
    def resources(self) -> Path:
        return self.folder / "Contents/Resources/resources"

    @property
    def site_packages(self) -> Path:
        return self.resources / "python/lib/python3.12/site-packages"

    @property
    def user_data(self) -> Path:
        return Path.home() / "Library/Application Support/TrendKnip"

    def install(self) -> None:
        with tempfile.TemporaryDirectory(prefix="trendknip-dmg-") as mount:
            run("hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, self.installer)
            try:
                link = Path(mount, "Applications")
                check(
                    link.is_symlink() and os.readlink(link) == "/Applications",
                    "The disk image has no link to the Applications folder.",
                )
                # "Replace" in the Finder removes the old app as a whole.
                shutil.rmtree(self.folder, ignore_errors=True)
                run("ditto", Path(mount, self.folder.name), self.folder)
            finally:
                run("hdiutil", "detach", "-force", mount)

    def uninstall(self) -> None:
        shutil.rmtree(self.folder)

    def ask_to_quit(self, pid: int) -> None:
        # The same request as Quit in the Dock. "tell application to quit" would
        # need the permission to control other apps.
        script = (
            "ObjC.import('AppKit');"
            f"const app = $.NSRunningApplication.runningApplicationWithProcessIdentifier({pid});"
            "if (app.isNil() || !app.terminate) throw new Error('the app did not accept Quit');"
        )
        run("osascript", "-l", "JavaScript", "-e", script)

    def all_processes(self) -> list[tuple[int, str]]:
        lines = run("ps", "-axww", "-o", "pid=,command=").splitlines()
        parts = (line.strip().split(None, 1) for line in lines)
        return [(int(part[0]), part[1]) for part in parts if len(part) == 2]

    def verify(self) -> None:
        super().verify()
        run("codesign", "--verify", "--deep", "--strict", self.folder)
        # Without both, macOS closes the app or refuses when the user wants to record.
        contents = self.folder / "Contents"
        reason = plistlib.loads((contents / "Info.plist").read_bytes()).get(MICROPHONE_REASON)
        check(reason, f"The app has no {MICROPHONE_REASON}.")
        for language in ("en", "nl"):
            translated = contents / f"Resources/{language}.lproj/InfoPlist.strings"
            check(
                MICROPHONE_REASON in translated.read_text(encoding="utf-8"),
                f"{translated} does not say why the app needs the microphone.",
            )
        rights = run("codesign", "--display", "--entitlements", "-", "--xml", self.folder)
        check(MICROPHONE_RIGHT in rights, f"The app is signed without {MICROPHONE_RIGHT}.")


class Windows(Platform):
    replaces_running_app = True

    def __init__(self, installer: Path) -> None:
        super().__init__(installer, Path(os.environ["LOCALAPPDATA"], "TrendKnip"))

    @property
    def program(self) -> Path:
        return self.folder / "trendknip.exe"

    @property
    def resources(self) -> Path:
        return self.folder / "resources"

    @property
    def site_packages(self) -> Path:
        return self.resources / "python/Lib/site-packages"

    @property
    def user_data(self) -> Path:
        return Path(os.environ["APPDATA"], "TrendKnip")

    def install(self) -> None:
        run(self.installer, "/S")

    def uninstall(self) -> None:
        # Copies itself to a temporary folder and returns at once.
        run(self.folder / "uninstall.exe", "/S")
        wait_until(lambda: not self.folder.exists(), UNINSTALL_TIMEOUT_S)

    @staticmethod
    def _powershell(command: str) -> str:
        utf8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8;"
        return run("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", utf8 + command)

    def ask_to_quit(self, pid: int) -> None:
        answer = self._powershell(f"(Get-Process -Id {pid}).CloseMainWindow()")
        check(answer.strip() == "True", "The app has no window that can be closed.")

    def all_processes(self) -> list[tuple[int, str]]:
        output = self._powershell(
            "ConvertTo-Json -Compress @(Get-CimInstance Win32_Process"
            " | Where-Object ExecutablePath | Select-Object ProcessId, ExecutablePath)"
        )
        return [(item["ProcessId"], item["ExecutablePath"]) for item in json.loads(output)]


class Smoke:
    def __init__(self, platform: Platform, home: Path) -> None:
        self.platform = platform
        self.home = home
        self.log = home / "logs" / "backend.log"
        self.app: subprocess.Popen[bytes] | None = None

    def log_text(self) -> str:
        # Decoding errors can occur while a line is being written.
        return self.log.read_text(encoding="utf-8", errors="replace") if self.log.exists() else ""

    def start(self) -> None:
        step("Starting the app")
        seen = len(self.log_text())
        started = time.monotonic()
        self.app = subprocess.Popen(
            [str(self.platform.program)],
            env={**os.environ, "TRENDKNIP_HOME": str(self.home)},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        app = self.app

        def ready() -> bool:
            check(app.poll() is None, f"The app stopped during the start, code {app.returncode}.")
            new_lines = self.log_text()[seen:].splitlines()
            return any("TrendKnip backend" in line and "ready" in line for line in new_lines)

        check(
            wait_until(ready, READY_TIMEOUT_S),
            f"The backend was not ready after {READY_TIMEOUT_S} seconds.",
        )
        seconds = time.monotonic() - started
        slow = f" (the goal is {READY_GOAL_S})" if seconds > READY_GOAL_S else ""
        print(f"    Ready after {seconds:.1f} seconds{slow}")
        # Proves that the search for leftovers below can find the processes at all.
        found = self.platform.processes()
        check(
            len(found) >= 2,
            f"Expected the app and its backend in {self.platform.folder}, found: {found}",
        )

    def make_video(self) -> None:
        """A video from a prompt: the voice, the drawing, and joining, with what is installed.

        The app does this through its window. Here the same backend is asked directly, started
        the way ``backend.rs`` does it.
        """
        step("Making a video from a prompt")
        resources = self.platform.resources
        python = resources / (
            "python/python.exe" if sys.platform == "win32" else "python/bin/python3"
        )
        outside = ("PYTHONHOME", "PYTHONPATH")
        environment = {key: value for key, value in os.environ.items() if key not in outside}
        environment |= {
            "TRENDKNIP_HOME": str(self.home),
            "TRENDKNIP_FFMPEG_DIR": str(resources / "ffmpeg"),
            "PYTHONNOUSERSITE": "1",
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        backend = subprocess.Popen(
            [str(python), "-m", "trendknip.server"],
            cwd=resources / "backend",
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        try:
            assert backend.stdin and backend.stdout
            token = "smoke" * 12
            backend.stdin.write(json.dumps({"token": token}).encode() + b"\n")
            backend.stdin.flush()
            port = json.loads(backend.stdout.readline().decode().partition(" ")[2])["port"]

            def ask(method: str, path: str, body: object = None) -> Any:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api{path}",
                    method=method,
                    data=None if body is None else json.dumps(body).encode(),
                    headers={"X-TrendKnip-Token": token, "Content-Type": "application/json"},
                )
                try:
                    with urllib.request.urlopen(request, timeout=60) as answer:
                        return json.load(answer)
                except urllib.error.HTTPError as error:
                    raise SmokeFailure(f"{method} {path}: {error.read().decode()}") from None

            voices = ask("GET", "/create/voices?language=en")
            print(f"    Voices: {[voice['name'] for voice in voices]}")
            # The app knows those of macOS and Windows. Linux only runs this to test the test.
            sources = ["kitten"] if sys.platform == "linux" else ["kitten", "system"]
            for source in sources:
                check(any(v["source"] == source for v in voices), f"No voice of {source}.")

            def states() -> dict[str, str]:
                return {s["id"]: s["state"] for s in ask("GET", "/create/voice-sets")["sets"]}

            def result(creation: dict[str, Any]) -> dict[str, Any]:
                def finished() -> bool:
                    nonlocal creation
                    creation = ask("GET", f"/create/{creation['id']}")
                    return creation["status"] != "working"

                check(wait_until(finished, VIDEO_TIMEOUT_S), f"The video is not done: {creation}")
                (video,) = creation["videos"]
                check(video["status"] == "done", f"The video failed: {video['error_code']}")
                return creation

            def make(prompt: str, pictures: str, **others: object) -> dict[str, Any]:
                # The app gets the recommended voice by itself, and the first video waits for it.
                creation = result(ask("POST", "/create", {"prompt": prompt, **others}))
                (video,) = creation["videos"]
                check(video["voice"]["source"] == "kitten", f"The voice is {video['voice']}.")
                (clip,) = ask("GET", f"/jobs/{creation['job_id']}/clips")
                seconds = clip["end_s"] - clip["start_s"]
                print(f"    {video['story']['title']!r}, {seconds:.1f} seconds")
                check(15 <= seconds <= 26, "That is not about 20 seconds.")
                used = {scene["picture"]["source"] for scene in video["story"]["scenes"]}
                print(f"    Pictures: {used}")
                check(pictures in used, f"Expected pictures of {pictures}.")
                check(pictures == "drawn" or "drawn" not in used, "An ad became a drawing.")
                return creation

            def seen(creation: dict[str, Any]) -> list[tuple[str, str]]:
                scenes = creation["videos"][0]["story"]["scenes"]
                return [(scene["text"], scene["picture"]["ref"]) for scene in scenes]

            print(f"    Voices that came by themselves: {states()}")
            story = make(STORY_PROMPT, "drawn")
            check(states()["kitten"] == "ready", f"The voices did not come: {states()}")
            for source in sources:
                now = story["videos"][0]["voice"]["id"]
                other = next(v for v in voices if v["source"] == source and v["id"] != now)
                begun = time.monotonic()
                path = f"/create/{story['id']}/videos/{story['videos'][0]['id']}/speak"
                spoken = result(ask("POST", path, {"voice": {"id": other["id"]}}))
                print(f"    {other['name']} after {time.monotonic() - begun:.1f} seconds")
                check(seen(spoken) == seen(story), "Another voice changed the story.")
                story = spoken
            # An ad needs real pictures, and here the only ones are those of the user.
            footage = self.home / "footage.mp4"
            ffmpeg = resources / "ffmpeg" / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
            run(ffmpeg, "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=30", footage)
            ask("POST", "/create/footage", {"path": str(footage)})
            make(AD_PROMPT, "own", options={"pictures": ["own"]})
        finally:
            backend.kill()
            backend.wait()

    def quit(self) -> None:
        step("Closing the app normally")
        assert self.app is not None
        self.platform.ask_to_quit(self.app.pid)
        try:
            code = self.app.wait(QUIT_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise SmokeFailure(
                f"The app was still open {QUIT_TIMEOUT_S} seconds after closing."
            ) from None
        check(code == 0, f"The app ended with code {code} instead of 0.")
        self.expect_no_processes("closing the app")

    def kill(self) -> None:
        step("Ending the app like a crash")
        assert self.app is not None
        self.app.kill()
        self.app.wait(QUIT_TIMEOUT_S)
        self.expect_no_processes("a crash of the app")

    def expect_no_processes(self, moment: str) -> None:
        if not wait_until(lambda: not self.platform.processes(), QUIT_TIMEOUT_S):
            left = "\n".join(f"  {pid} {path}" for pid, path in self.platform.processes())
            raise SmokeFailure(f"Still running after {moment}:\n{left}")
        print("    No processes left")

    def files(self) -> set[Path]:
        return {path.relative_to(self.platform.folder) for path in self.platform.folder.rglob("*")}

    def replace_over_existing(self, installed: set[Path]) -> None:
        platform = self.platform
        stale = [
            platform.resources / "backend/trendknip/removed_in_new_version.py",
            platform.site_packages / "removed_package/__init__.py",
        ]
        if platform.replaces_running_app:
            self.start()
        step("Installing over the existing version")
        for path in stale:
            check(
                path.parent.parent.is_dir(), f"Unexpected layout: {path.parent.parent} is missing."
            )
            path.parent.mkdir(exist_ok=True)
            path.write_text("raise ImportError('old file')\n", encoding="utf-8")
        platform.install()
        left = [str(path) for path in stale if path.exists()]
        check(not left, f"Old files survived the new installation: {left}")
        self.expect_no_processes("installing over the existing version")
        self.expect_same_files(installed, "installing over the existing version")
        platform.verify()

    def expect_same_files(self, installed: set[Path], moment: str) -> None:
        now = self.files()
        extra, missing = sorted(now - installed), sorted(installed - now)
        check(
            not extra and not missing,
            f"The installed files changed after {moment}."
            f"\n  new: {[str(p) for p in extra[:20]]}\n  gone: {[str(p) for p in missing[:20]]}",
        )

    def uninstall(self) -> None:
        step("Uninstalling")
        data = self.platform.user_data
        marker = data / "smoke-test.txt"
        created = not data.exists()
        data.mkdir(parents=True, exist_ok=True)
        marker.write_text("TrendKnip installation test\n", encoding="utf-8")
        try:
            self.platform.uninstall()
            check(
                not self.platform.folder.exists(),
                f"{self.platform.folder} still exists after uninstalling.",
            )
            check(marker.exists(), f"Uninstalling removed user data from {data}.")
            check((self.home / DATABASE).exists(), "Uninstalling removed the database.")
        finally:
            marker.unlink(missing_ok=True)
            if created:
                shutil.rmtree(data, ignore_errors=True)

    def run(self) -> None:
        platform = self.platform
        step(f"Installing {platform.installer.name}")
        platform.install()
        check(platform.program.is_file(), f"{platform.program} was not installed.")
        platform.verify()
        installed = self.files()

        self.start()
        self.quit()
        if platform.has_backend:
            self.make_video()
        self.start()
        self.kill()
        # Files written next to the program break the macOS signature and stay
        # behind after an update.
        self.expect_same_files(installed, "using the app")

        self.replace_over_existing(installed)
        self.start()
        self.quit()
        self.uninstall()

    def clean_up(self) -> None:
        """Leave nothing running after a failure, or the next steps would hang."""
        if self.app and self.app.poll() is None:
            self.app.kill()


def test_installation(platform: Platform) -> int:
    """Run everything, and return the exit code for the process."""
    # Paths and logs may contain characters the Windows console cannot show.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # type: ignore[union-attr]
    with tempfile.TemporaryDirectory(prefix="trendknip-smoke-", ignore_cleanup_errors=True) as home:
        smoke = Smoke(platform, Path(home).resolve())
        try:
            smoke.run()
        except (SmokeFailure, OSError, subprocess.SubprocessError) as error:
            print(f"\nFAILED: {error}", file=sys.stderr)
            print(f"\nEnd of the backend log:\n{smoke.log_text()[-4000:]}", file=sys.stderr)
            return 1
        finally:
            smoke.clean_up()
    print("\nPASSED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Test an installer from start to finish.")
    parser.add_argument("installer", type=Path)
    installer = parser.parse_args().installer.resolve()
    if not installer.is_file():
        parser.error(f"{installer} does not exist")

    systems: dict[str, type[MacOS | Windows]] = {"darwin": MacOS, "win32": Windows}
    if sys.platform not in systems:
        parser.error("this test only runs on macOS and Windows")
    platform = systems[sys.platform](installer)
    if platform.folder.exists():
        parser.error(f"{platform.folder} already exists. Uninstall TrendKnip first.")

    return test_installation(platform)


if __name__ == "__main__":
    sys.exit(main())
