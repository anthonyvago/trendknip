"""Let the installed app update itself, and check the result. Run by test_update.sh.

    python scripts/update_test.py --old 0.1.0 --new 0.1.1 build/update-test

The folder holds the results of both builds, in a folder per version. The app fetches
the update from a server in this script and is used through its own window: on Windows
with the remote debugging of WebView2, elsewhere with src-tauri/src/update_test.rs.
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
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Protocol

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
DEBUG_PORT = 47912
SCREEN_TIMEOUT_S = 60
INSTALL_TIMEOUT_S = 300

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
CHECK = "Check now"
CURRENT = "You have the latest version."
AVAILABLE = "Version {version} is available"
DOWNLOAD = "Download update"
BAD_SIGNATURE = "The update was not installed because its signature is not valid."
INSTALL = "Install and restart"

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


class Window(Protocol):
    def open_updates(self) -> None: ...
    def text(self) -> str: ...
    def click(self, button: str) -> None: ...


class ScriptWindow:
    """Runs JavaScript in the window through src-tauri/src/update_test.rs."""

    OPEN = "location.hash = '#/settings/updates'; true"
    TEXT = "document.body ? document.body.innerText : ''"
    CLICK = """(() => {
        const button = [...document.querySelectorAll('button')]
            .find((item) => item.textContent.trim() === NAME && !item.disabled);
        button?.click();
        return Boolean(button);
    })()"""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def _evaluate(self, script: str) -> Any:
        # A window that is still loading, or closing, may lose a question. Asking again
        # is safe: each script does nothing until the page has what it looks for.
        result: list[Any] = []

        def ask() -> bool:
            # Never used before, or the answer to an older question could be taken for this one.
            question = self._folder / f"{uuid.uuid4().hex}.js"
            answer = question.with_suffix(".json")
            unfinished = question.with_suffix(".tmp")
            unfinished.write_text(script, encoding="utf-8")
            unfinished.replace(question)
            if not wait_until(answer.exists, 5):
                question.unlink(missing_ok=True)
                return False
            result.append(json.loads(answer.read_text(encoding="utf-8") or "null"))
            return result[-1] is not None

        check(wait_until(ask, SCREEN_TIMEOUT_S), "The window does not answer.")
        return result[-1]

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


class PlaywrightWindow:
    """Real mouse clicks, through the remote debugging of WebView2."""

    def __init__(self, page: Any) -> None:
        self._page = page

    def open_updates(self) -> None:
        self._page.evaluate("location.hash = '#/settings/updates'")

    def text(self) -> str:
        return str(self._page.inner_text("body"))

    def click(self, button: str) -> None:
        self._page.get_by_role("button", name=button, exact=True).click(
            timeout=SCREEN_TIMEOUT_S * 1000
        )


@contextlib.contextmanager
def open_window(folder: Path) -> Iterator[Window]:
    if sys.platform != "win32":
        yield ScriptWindow(folder)
        return
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as playwright:
        pages: list[Any] = []

        def connect() -> bool:
            with contextlib.suppress(Error):
                browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{DEBUG_PORT}")
                pages.extend(page for context in browser.contexts for page in context.pages)
            return bool(pages)

        check(wait_until(connect, SCREEN_TIMEOUT_S), "WebView2 has no remote debugging.")
        yield PlaywrightWindow(pages[0])


def expect_text(window: Window, text: str) -> None:
    if not wait_until(lambda: text in window.text(), SCREEN_TIMEOUT_S):
        raise SmokeFailure(f"The window does not show {text!r}, but:\n{window.text()}")
    print(f"    The window shows: {text}")


# --------------------------------------------------------------------------
# The installed app
# --------------------------------------------------------------------------


class InstalledApp:
    """Finds the app by its program, because an update brings a new process."""

    def __init__(self, platform: Platform, folder: Path) -> None:
        self.platform = platform
        # The usual folder, because the app that the installer starts gets no settings
        # from this script.
        self.home = platform.user_data
        self.folder = folder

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
        settings = {
            "TRENDKNIP_HOME": str(self.home),
            "TRENDKNIP_UPDATE_TEST_FOLDER": str(self.folder),
            "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-port={DEBUG_PORT}",
            # Only for Linux, where the updater replaces a single file.
            "APPIMAGE": str(self.platform.program),
        }
        if sys.platform == "darwin":
            # Like the Finder does. A program started directly would have the rights of
            # this script, and macOS guards changes to installed apps.
            command = ["open", "-n", "-a", str(self.platform.folder)]
            for name, value in settings.items():
                command += ["--env", f"{name}={value}"]
            run(*command)
        else:
            subprocess.Popen(
                [str(self.platform.program)],
                env={**os.environ, **settings},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        self.wait_until_ready(before, READY_TIMEOUT_S)

    def wait_until_ready(self, before: int, timeout: float) -> None:
        check(
            wait_until(lambda: self.ready_count() > before and self.app_processes(), timeout),
            f"The app was not ready after {timeout} seconds.",
        )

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
    check(found == version, f"Version {found} is installed instead of {version}.")
    if window:
        expect_text(window, INSTALLED.format(version=version))


# --------------------------------------------------------------------------
# The test
# --------------------------------------------------------------------------


def test_update(app: InstalledApp, server: UpdateServer, old: str, new: str) -> None:
    platform = app.platform
    step(f"Installing version {old}")
    platform.install()
    app.home.mkdir(parents=True)
    (app.home / "config.json").write_text(json.dumps(SETTINGS), encoding="utf-8")
    app.start(old)
    before = app.add_user_data()

    with open_window(app.folder) as window:
        window.open_updates()
        expect_version(platform, window, old)

        step("Offering a damaged update")
        window.click(CHECK)
        expect_text(window, AVAILABLE.format(version=new))
        window.click(DOWNLOAD)
        expect_text(window, BAD_SIGNATURE)
        expect_version(platform, window, old)

    # The version that refused has to go on working, also after a restart.
    app.quit()
    app.start(old)

    with open_window(app.folder) as window:
        step("Offering the right update")
        server.damaged = False
        window.open_updates()
        window.click(CHECK)
        expect_text(window, AVAILABLE.format(version=new))
        window.click(DOWNLOAD)
        old_processes = {pid for pid, _ in platform.processes()}
        ready_before = app.ready_count()
        expect_text(window, INSTALL)
        window.click(INSTALL)

    step("Waiting until the new version starts by itself")
    app.wait_until_ready(ready_before, INSTALL_TIMEOUT_S)
    left = {pid for pid, _ in platform.processes()} & old_processes
    check(not left, f"Processes of the old version are still running: {left}")
    check(len(app.app_processes()) == 1, f"Running: {platform.processes()}")
    expect_version(platform, None, new)
    platform.verify()

    app.quit()
    app.start(new)
    with open_window(app.folder) as window:
        window.open_updates()
        expect_version(platform, window, new)
        window.click(CHECK)
        expect_text(window, CURRENT)
    check(app.user_data() == before, f"The user data changed:\n{before}\n{app.user_data()}")
    print("    The user data is still there")
    app.quit()
    platform.uninstall()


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
        for path in (platform.folder, platform.user_data):
            if path.exists():
                parser.error(f"{path} already exists. Run this on a computer without TrendKnip.")
        app = InstalledApp(platform, folder)
        server = UpdateServer(
            target, options.new, builds / options.new / update.format(version=options.new)
        )
        try:
            test_update(app, server, options.old, options.new)
        except Exception as error:  # Playwright has errors of its own.
            print(f"\nFAILED: {type(error).__name__}: {error}", file=sys.stderr)
            print(f"\nEnd of the backend log:\n{app.log_text()[-4000:]}", file=sys.stderr)
            return 1
        finally:
            end_processes(platform)
            server.close()
            shutil.rmtree(platform.user_data, ignore_errors=True)
    print("\nPASSED")
    return 0


if __name__ == "__main__":
    # Texts of the app can contain characters the Windows console cannot show.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # type: ignore[union-attr]
    sys.exit(main())
