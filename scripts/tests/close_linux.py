"""Closing the app while something is running (SPECIFICATION.md, 5.5), in a real window.

Called by scripts/test_shell_linux.sh --close, with a program that has the interface in it
and listens to scripts, as scripts/test_update.sh builds it. The work is pretended: the
installed backend says that an export runs for as long as a file exists.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shell_linux import LinuxDevelopmentBuild
from smoke_installed import Smoke, SmokeFailure, check, run, step, wait_until
from update_test import CONTROL, Window

#: ANSWER_TIMEOUT in close.rs.
ANSWER_TIMEOUT_S = 5
SCREEN_TIMEOUT_S = 20

CLOSE_ANYWAY = """(() => {
    const button = [...document.querySelectorAll('dialog button')]
        .find((item) => item.textContent === 'Close anyway');
    setTimeout(() => button.click(), 500);
    return true;
})()"""

PRETENDED = """
from . import paths as _paths
WORK["export"] = lambda: (_paths.root() / "working").exists()
"""


class Session(Smoke):
    def __init__(self, platform: LinuxDevelopmentBuild, home: Path, window: Window) -> None:
        super().__init__(platform, home)
        self.window = window
        self.working = home / "working"

    def ask(self) -> None:
        assert self.app
        self.platform.ask_to_quit(self.app.pid)

    def is_open(self) -> bool:
        assert self.app
        return self.app.poll() is None

    def is_visible(self) -> bool:
        assert self.app
        lines = [line.split(None, 4) for line in run("wmctrl", "-l", "-p").splitlines()]
        return any(int(owner) == self.app.pid for _, _, owner, *_ in lines)

    def crash_backend(self) -> None:
        assert self.app
        for pid, _ in self.platform.processes():
            if pid != self.app.pid:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)

    def dialog(self) -> str:
        # An object, because an empty text counts as no answer.
        script = "({ text: document.querySelector('dialog[open]')?.innerText ?? '' })"
        return str(self.window._evaluate(script)["text"])

    def ask_and_see_dialog(self) -> None:
        self.ask()
        check(wait_until(self.dialog, SCREEN_TIMEOUT_S), "The app did not ask.")
        time.sleep(ANSWER_TIMEOUT_S + 2)
        check(self.is_open(), "The app closed while the user was choosing.")

    def expect_closed(self, moment: str, seconds: float = SCREEN_TIMEOUT_S) -> None:
        assert self.app
        check(wait_until(lambda: not self.is_open(), seconds), f"Still open after {moment}.")
        check(self.app.returncode == 0, f"Code {self.app.returncode} after {moment}.")
        self.expect_no_processes(moment)

    def start_ready(self) -> None:
        self.start()
        ready = "document.querySelector('#root')?.children.length > 0"
        check(wait_until(lambda: self.window._evaluate(ready), SCREEN_TIMEOUT_S), "No interface.")


def test_closing(session: Session) -> None:
    session.start_ready()
    step("Closing while nothing is running")
    session.ask()
    session.expect_closed("closing without work")

    session.start_ready()
    step("Closing during an export: cancel, and close anyway")
    session.working.touch()
    session.ask_and_see_dialog()
    print("    " + session.dialog().replace("\n", "\n    "))
    session.window.click("Cancel")
    check(wait_until(lambda: not session.dialog(), SCREEN_TIMEOUT_S), "The question stays.")
    check(session.is_open(), "Cancel closed the app.")
    session.ask_and_see_dialog()
    # Later, or the app is gone before it can say that it clicked.
    session.window._evaluate(CLOSE_ANYWAY)
    session.expect_closed("closing anyway")

    session.start_ready()
    step("Going on in the background, and closing when the work is done")
    session.ask_and_see_dialog()
    session.window.click("Keep working in the background")
    check(wait_until(lambda: not session.is_visible(), SCREEN_TIMEOUT_S), "The window stays.")
    time.sleep(ANSWER_TIMEOUT_S)
    check(session.is_open(), "The app closed before the work was done.")
    session.working.unlink()
    session.expect_closed("finishing the work", 90)

    session.start_ready()
    step("The backend stops for good while the app goes on in the background")
    session.working.touch()
    session.ask_and_see_dialog()
    session.window.click("Keep working in the background")
    check(wait_until(lambda: not session.is_visible(), SCREEN_TIMEOUT_S), "The window stays.")
    for _ in range(2):  # it comes back twice, see backend.rs
        ready = session.log_text().count("ready.")
        session.crash_backend()
        check(
            wait_until(lambda ready=ready: session.log_text().count("ready.") > ready, 60),
            "The backend did not come back.",
        )
    check(not session.is_visible(), "The window came back too early.")
    session.crash_backend()
    check(wait_until(session.is_visible, SCREEN_TIMEOUT_S), "The window with the error stays away.")
    session.ask()
    session.expect_closed("closing without a backend")

    session.start_ready()
    step("Closing when the interface has stopped")
    session.working.touch()
    # Only the part that runs scripts of the page: the app itself keeps going.
    session.window._evaluate("setTimeout(() => { for (;;) { /* never ends */ } }, 500); true")
    time.sleep(2)
    session.ask()
    session.expect_closed("closing with a stopped interface", ANSWER_TIMEOUT_S + 15)


def main() -> int:
    program = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="trendknip-close-") as folder:
        root = Path(folder).resolve()
        # Where the program looks for scripts, see src-tauri/src/update_test.rs.
        shutil.rmtree(CONTROL, ignore_errors=True)
        CONTROL.mkdir()
        platform = LinuxDevelopmentBuild(program, root / "app")
        session = Session(platform, root / "home", Window())
        try:
            platform.install()
            activity = platform.resources / "backend/trendknip/activity.py"
            activity.write_text(activity.read_text(encoding="utf-8") + PRETENDED, encoding="utf-8")
            test_closing(session)
        except SmokeFailure as error:
            print(f"\nFAILED: {error}", file=sys.stderr)
            return 1
        finally:
            session.clean_up()
            shutil.rmtree(CONTROL, ignore_errors=True)
    print("\nThe app asks before it closes, and always closes in the end.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
