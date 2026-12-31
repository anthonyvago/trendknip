"""Let the installed app update itself, and check the result. Run by test_update.sh.

    python scripts/update_test.py --old 0.1.0 --new 0.1.1 build/update-test

The folder holds the results of both builds, in a folder per version. The app fetches
the update from a server in this script. It is used through its own window, with the
remote control in src-tauri/src/update_test.rs.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from smoke_installed import (
    DATABASE,
    QUIT_TIMEOUT_S,
    READY_TIMEOUT_S,
    MacOS,
    Platform,
    SmokeFailure,
    Windows,
    check,
    run,
    step,
    wait_until,
)

SERVER_PORT = 47911  # UPDATE_TEST_SERVER in lib/build_common.sh
ANSWER_TIMEOUT_S = 20
SCREEN_TIMEOUT_S = 90
#: A virus scanner looks at thousands of new files.
INSTALL_TIMEOUT_S = 600
#: The same folder as in update_test.rs.
CONTROL = Path.home() / "trendknip-update-test"

#: sys.platform -> name in latest.json, the installer, and the file of the update.
FILES = {
    "darwin": (
        "darwin-aarch64",
        "TrendKnip_{version}_aarch64.dmg",
        "TrendKnip_{version}_aarch64.app.tar.gz",
    ),
    "win32": (
        "windows-x86_64",
        "TrendKnip_{version}_x64-setup.exe",
        "TrendKnip_{version}_x64-setup.exe",
    ),
    "linux": ("linux-x86_64", "trendknip", "trendknip"),
}

#: The texts on the screen, from frontend/src/i18n/en.
INSTALLED = "Installed version: {version}"
CHECK = "Look for updates"
CURRENT = "You have the newest version"
AVAILABLE = "Version {version} is available"
#: The button in the corner of the window. It opens the pop-up with the other buttons.
DOWNLOAD = "Download update {version}"
BAD_SIGNATURE = "The update was damaged or could not be trusted, so it was not installed."
CLOSE = "Close"
READY = "Version {version} is ready to install."
INSTALL = "Install update"
UPDATED = "TrendKnip has been updated to {version}"
CONTINUE = "Continue"

SETTINGS: dict[str, dict[str, object]] = {
    "general": {
        "language": "en",
        "terms_accepted_at": "2026-01-01T00:00:00+00:00",
        "onboarding_done": True,
    },
    # The test clicks itself, so nothing may happen by itself.
    "updates": {"auto_check": False, "auto_download": False, "channel": "beta"},
}
TOPIC = ("update-test", "topic", "Update test", '{"query": "update test"}', 0, "2026-01-01")


# --------------------------------------------------------------------------
# The server with the update
# --------------------------------------------------------------------------


class UpdateServer:
    """Offers one version on the channel ``beta``, damaged as long as ``damaged`` is set."""

    def __init__(self, target: str, version: str, update: Path) -> None:
        self.damaged = True
        address = f"http://127.0.0.1:{SERVER_PORT}"
        signature = update.with_name(update.name + ".sig").read_text(encoding="utf-8")
        manifest = {
            "version": version,
            "notes": "From the update test",
            "platforms": {target: {"signature": signature, "url": f"{address}/update"}},
        }
        content = update.read_bytes()
        # One other byte in the middle: still a file of the right size and kind.
        middle = len(content) // 2
        damaged = content[:middle] + bytes([content[middle] ^ 1]) + content[middle + 1 :]

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler) -> None:  # noqa: N805 - self is the server here
                answers = {
                    "/beta/latest.json": json.dumps(manifest).encode(),
                    "/update": damaged if self.damaged else content,
                }
                body = answers.get(handler.path)
                handler.send_response(404 if body is None else 200)
                handler.send_header("Content-Length", str(len(body or b"")))
                handler.end_headers()
                with contextlib.suppress(ConnectionError):
                    handler.wfile.write(body or b"")

            def log_message(self, *_: object) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", SERVER_PORT), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()


# --------------------------------------------------------------------------
# Using the window
# --------------------------------------------------------------------------


class Window:
    """Runs JavaScript in the window through src-tauri/src/update_test.rs."""

    OPEN = "location.hash = '#/settings/updates'; true"
    TEXT = "document.body ? document.body.innerText : ''"
    CLICK = """(() => {
        const button = [...document.querySelectorAll('button')]
            .find((item) => item.textContent.trim() === NAME && !item.disabled);
        button?.click();
        return Boolean(button);
    })()"""

    RECORDING = """({
        secure: isSecureContext,
        devices: Boolean(navigator.mediaDevices?.getUserMedia),
        kinds: ['audio/webm;codecs=opus', 'audio/mp4'].filter(
            (kind) => window.MediaRecorder?.isTypeSupported(kind)).join(' '),
    })"""
    ASK = """(() => {
        window.asked = 'waiting';
        navigator.mediaDevices.getUserMedia({ DEVICE: true }).then(
            (stream) => {
                stream.getTracks().forEach((track) => track.stop());
                window.asked = 'on';
            },
            (error) => (window.asked = error.name));
        return true;
    })()"""
    ANSWER = "window.asked"

    def _ask(self, script: str) -> Any:
        """Return the result, or None if the page was loading or closing and lost the question."""
        # A new name each time, or the answer to an older question could be taken for this one.
        question = CONTROL / f"{uuid.uuid4().hex}.js"
        unfinished = question.with_suffix(".tmp")
        unfinished.write_text(script, encoding="utf-8")
        replace(unfinished, question)
        found: list[Any] = []

        def answered() -> bool:
            # A virus scanner can hold the answer for a moment.
            with contextlib.suppress(OSError):
                text = question.with_suffix(".json").read_text(encoding="utf-8")
                found.append(json.loads(text or "null"))
            return bool(found)

        if not wait_until(answered, ANSWER_TIMEOUT_S):
            question.unlink(missing_ok=True)
        return found[0] if found else None

    def _evaluate(self, script: str) -> Any:
        found: list[Any] = []

        def answered() -> bool:
            found[:] = [self._ask(script)]
            return found[0] is not None

        check(wait_until(answered, SCREEN_TIMEOUT_S), "The window does not answer.")
        return found[0]

    def check_microphone(self) -> None:
        """Can the page of the installed app record, and nothing more than that?

        The computers of GitHub have no microphone, so the answer has to be that there is
        none, and not that the app may not use one.
        """
        found = self._evaluate(self.RECORDING)
        print(f"    Recording in this window: {found}", flush=True)
        if sys.platform == "linux":
            return  # the app is not made for it, and WebKitGTK often comes without
        check(
            found["secure"] and found["devices"] and found["kinds"],
            f"The window cannot record: {found}",
        )
        if sys.platform == "darwin":
            return  # macOS would put a question on the screen that nobody answers
        microphone, camera = self._ask_for("audio"), self._ask_for("video")
        # A computer that does have a microphone turns it on, and off again.
        check(microphone in ("NotFoundError", "on"), f"The microphone: {microphone}")
        check(camera != "on", "The page can use the camera.")

    def _ask_for(self, device: str) -> str:
        """The name of the error, or ``on``."""
        self._evaluate(self.ASK.replace("DEVICE", device))
        answered = wait_until(lambda: self._evaluate(self.ANSWER) != "waiting", SCREEN_TIMEOUT_S)
        check(answered, f"No answer about {device}.")
        answer = str(self._evaluate(self.ANSWER))
        print(f"    Asking for {device}: {answer}", flush=True)
        return answer

    def open_updates(self) -> None:
        self._evaluate(self.OPEN)

    def text(self) -> str:
        return str(self._evaluate(self.TEXT))

    def click(self, button: str) -> None:
        script = self.CLICK.replace("NAME", json.dumps(button))
        check(
            wait_until(lambda: self._evaluate(script), SCREEN_TIMEOUT_S),
            f"There is no button {button!r}. The window shows:\n{self.text()}",
        )
        print(f"    Clicked: {button}", flush=True)


def replace(source: Path, target: Path) -> None:
    def moved() -> bool:
        with contextlib.suppress(PermissionError):
            source.replace(target)
        return target.exists() or not source.exists()

    check(wait_until(moved, 10), f"{source} is held by another program.")


def expect_text(window: Window, text: str) -> None:
    if not wait_until(lambda: text in window.text(), SCREEN_TIMEOUT_S):
        raise SmokeFailure(f"The window does not show {text!r}, but:\n{window.text()}")
    print(f"    The window shows: {text}", flush=True)


# --------------------------------------------------------------------------
# The installed app
# --------------------------------------------------------------------------


class InstalledApp:
    """Finds the app by its program, because an update brings a new process."""

    def __init__(self, platform: Platform) -> None:
        self.platform = platform
        self.home = platform.user_data

    def app_processes(self) -> list[int]:
        program = str(self.platform.program).lower()
        return [pid for pid, path in self.platform.processes() if path.lower().startswith(program)]

    def log_text(self) -> str:
        log = self.home / "logs" / "backend.log"
        return log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""

    def ready_count(self) -> int:
        return sum(
            "TrendKnip backend" in line and "ready" in line for line in self.log_text().splitlines()
        )

    def start(self, version: str) -> None:
        step(f"Starting version {version}")
        before = self.ready_count()
        if sys.platform == "darwin":
            # Like the Finder does. A program started directly would have the rights of
            # this script, and macOS guards changes to installed apps.
            run("open", "-n", self.platform.folder)
        else:
            settings: dict[str, str] = {}
            if sys.platform == "linux":  # no installer: a folder of our own, and a single file
                settings["TRENDKNIP_HOME"] = str(self.home)
                settings["APPIMAGE"] = str(self.platform.program)
            subprocess.Popen(
                [str(self.platform.program)],
                cwd=self.platform.folder.parent,  # nothing may lock the folder of the app
                env={**os.environ, **settings},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        self.wait_until_ready(before, READY_TIMEOUT_S)

    def wait_until_ready(self, before: int, timeout: float) -> None:
        started = time.monotonic()
        check(
            wait_until(lambda: self.ready_count() > before and self.app_processes(), timeout),
            f"The app was not ready after {timeout} seconds.",
        )
        print(f"    Ready after {time.monotonic() - started:.0f} seconds", flush=True)

    def quit(self) -> None:
        step("Closing the app")
        for pid in self.app_processes():
            self.platform.ask_to_quit(pid)
        gone = wait_until(lambda: not self.platform.processes(), QUIT_TIMEOUT_S)
        check(gone, f"Still running after closing: {self.platform.processes()}")

    def add_user_data(self) -> dict[str, object]:
        with contextlib.closing(sqlite3.connect(self.home / DATABASE, timeout=10)) as database:
            database.execute(
                "INSERT INTO feed_sources (id, kind, label, params_json, enabled, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                TOPIC,
            )
            database.commit()
        clip = self.home / "exports" / "update test.mp4"
        clip.parent.mkdir(exist_ok=True)
        clip.write_bytes(b"clip")
        return self.user_data()

    def user_data(self) -> dict[str, object]:
        settings = json.loads((self.home / "config.json").read_text(encoding="utf-8"))
        with contextlib.closing(sqlite3.connect(self.home / DATABASE, timeout=10)) as database:
            topics = database.execute("SELECT id, label FROM feed_sources ORDER BY id").fetchall()
        return {
            "settings": {name: settings[name] for name in SETTINGS},
            "topics": topics,
            "clips": sorted(path.name for path in (self.home / "exports").iterdir()),
        }


def installed_version(platform: Platform) -> str | None:
    """What the system says about the program, or None on Linux."""
    if sys.platform == "darwin":
        plist = platform.folder / "Contents/Info.plist"
        return run("plutil", "-extract", "CFBundleShortVersionString", "raw", plist).strip()
    if sys.platform == "win32":
        program = str(platform.program).replace("'", "''")
        script = f"(Get-Item -LiteralPath '{program}').VersionInfo.ProductVersion"
        return run("powershell.exe", "-NoProfile", "-Command", script).strip()
    return None


def expect_version(platform: Platform, window: Window | None, version: str) -> None:
    """On Linux only the shell is replaced, so there these numbers say nothing."""
    found = installed_version(platform)
    if found is None:
        return
    check(found.startswith(version), f"Version {found} is installed instead of {version}.")
    if window:
        expect_text(window, INSTALLED.format(version=version))


# --------------------------------------------------------------------------
# The test
# --------------------------------------------------------------------------


def test_update(app: InstalledApp, server: UpdateServer, old: str, new: str) -> None:
    platform = app.platform
    window = Window()
    step(f"Installing version {old}")
    platform.install()
    app.home.mkdir(parents=True)
    (app.home / "config.json").write_text(json.dumps(SETTINGS), encoding="utf-8")
    app.start(old)
    before = app.add_user_data()
    window.open_updates()
    expect_version(platform, window, old)

    step("Looking for the microphone")
    window.check_microphone()

    step("Offering a damaged update")
    window.click(CHECK)
    expect_text(window, AVAILABLE.format(version=new))
    window.click(DOWNLOAD.format(version=new))
    expect_text(window, BAD_SIGNATURE)
    window.click(CLOSE)
    expect_version(platform, window, old)

    # The version that refused has to go on working, also after a restart.
    app.quit()
    app.start(old)

    step("Offering the right update")
    server.damaged = False
    window.open_updates()
    window.click(CHECK)
    expect_text(window, AVAILABLE.format(version=new))
    window.click(DOWNLOAD.format(version=new))
    expect_text(window, READY.format(version=new))
    ready_before = app.ready_count()
    window.click(INSTALL)

    step("Waiting until the new version starts by itself")
    app.wait_until_ready(ready_before, INSTALL_TIMEOUT_S)
    check(len(app.app_processes()) == 1, f"Running: {platform.processes()}")
    platform.verify()
    if installed_version(platform):
        expect_text(window, UPDATED.format(version=new))
        window.click(CONTINUE)
    window.open_updates()
    expect_version(platform, window, new)
    window.click(CHECK)
    expect_text(window, CURRENT)
    check(app.user_data() == before, f"The user data changed:\n{before}\n{app.user_data()}")
    print("    The user data is still there")
    app.quit()
    platform.uninstall()


def start_desktop() -> None:
    """The installer starts the app with the rights of the desktop, so there has to be one."""
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    if not user32.GetShellWindow():
        print("    This computer shows no desktop. Starting it.", flush=True)
        subprocess.Popen(["explorer.exe"])
        check(wait_until(user32.GetShellWindow, 60), "The Windows desktop did not start.")


def explain_failure(app: InstalledApp, screenshot: Path) -> None:
    """Everything that helps to understand it without another run."""

    def show(title: str, content: object) -> None:
        print(f"\n--- {title}\n{content}", file=sys.stderr, flush=True)

    all_processes = app.platform.all_processes

    def tail(path: Path) -> str:
        return path.read_text(encoding="utf-8", errors="replace")[-6000:]

    take = {
        "darwin": ["screencapture", "-x", str(screenshot)],
        "linux": ["import", "-window", "root", str(screenshot)],
        "win32": [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "Add-Type -AssemblyName System.Windows.Forms, System.Drawing;"
            "$area = [Windows.Forms.SystemInformation]::VirtualScreen;"
            "$image = New-Object Drawing.Bitmap $area.Width, $area.Height;"
            "[Drawing.Graphics]::FromImage($image)"
            ".CopyFromScreen($area.Location, [Drawing.Point]::Empty, $area.Size);"
            f"$image.Save('{screenshot}')",
        ],
    }
    for title, get in (
        ("What the shell and the updater report", lambda: tail(CONTROL / "shell.log")),
        ("What the backend reports", lambda: app.log_text()[-6000:]),
        ("Processes of the app", app.platform.processes),
        # Without arguments, because the log of the run is public.
        (
            "All programs",
            lambda: sorted({Path(path.split(" -")[0]).name for _, path in all_processes()}),
        ),
        ("Installed version", lambda: installed_version(app.platform)),
        ("Files of the app", lambda: sorted(p.name for p in app.platform.folder.iterdir())),
        ("Control folder", lambda: sorted(path.name for path in CONTROL.iterdir())),
        ("Picture of the screen", lambda: run(*take[sys.platform], timeout=60) or screenshot),
    ):
        try:
            show(title, get())
        except Exception as error:  # One missing part must not hide the others.
            show(title, f"not available: {type(error).__name__}: {error}")


def make_platform(installer: Path, folder: Path) -> Platform:
    if sys.platform == "darwin":
        return MacOS(installer)
    if sys.platform == "win32":
        return Windows(installer)
    sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
    from shell_linux import LinuxDevelopmentBuild

    return LinuxDevelopmentBuild(installer, folder / "app")


def end_processes(platform: Platform) -> None:
    """Leave nothing running after a failure, or the next steps would hang."""
    for pid, _ in platform.processes():
        with contextlib.suppress(OSError):
            os.kill(pid, 9)


def main() -> int:
    parser = argparse.ArgumentParser(description="Test an update from within the app.")
    parser.add_argument("--old", required=True)
    parser.add_argument("--new", required=True)
    parser.add_argument("builds", type=Path)
    options = parser.parse_args()
    target, installer, update = FILES[sys.platform]
    builds = options.builds.resolve()

    with tempfile.TemporaryDirectory(
        prefix="trendknip-update-", ignore_cleanup_errors=True
    ) as name:
        folder = Path(name).resolve()
        old_installer = builds / options.old / installer.format(version=options.old)
        platform = make_platform(old_installer, folder)
        for path in (platform.folder, platform.user_data, CONTROL):
            if path.exists():
                parser.error(f"{path} already exists. Run this on a computer without TrendKnip.")
        app = InstalledApp(platform)
        start_desktop()
        CONTROL.mkdir()
        server = UpdateServer(
            target, options.new, builds / options.new / update.format(version=options.new)
        )
        try:
            test_update(app, server, options.old, options.new)
        except Exception as error:
            print(f"\nFAILED: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
            explain_failure(app, builds / "failure.png")
            return 1
        finally:
            end_processes(platform)
            server.close()
            for path in (platform.user_data, CONTROL):
                shutil.rmtree(path, ignore_errors=True)
    print("\nPASSED")
    return 0


if __name__ == "__main__":
    # Texts of the app can contain characters the Windows console cannot show.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # type: ignore[union-attr]
    sys.exit(main())
