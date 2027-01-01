"""Whether this computer runs on its battery, so work that can wait does wait."""

from __future__ import annotations

import ctypes
import subprocess
import sys
import time
from pathlib import Path

_KEPT_S = 30.0
_known: tuple[float, bool] = (-_KEPT_S, False)


def on_battery() -> bool:
    """False when the computer does not say."""
    global _known
    asked, answer = _known
    if time.monotonic() - asked > _KEPT_S:
        try:
            answer = _ask()
        except (OSError, subprocess.SubprocessError, AttributeError):
            answer = False
        _known = (time.monotonic(), answer)
    return answer


class _PowerStatus(ctypes.Structure):
    _fields_ = (
        ("line", ctypes.c_ubyte),
        ("battery", ctypes.c_ubyte),
        ("percent", ctypes.c_ubyte),
        ("saver", ctypes.c_ubyte),
        ("left_s", ctypes.c_ulong),
        ("full_s", ctypes.c_ulong),
    )


def _ask() -> bool:
    if sys.platform == "win32":
        status = _PowerStatus()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            return False
        return status.line == 0 or status.saver == 1
    if sys.platform == "darwin":
        said = subprocess.run(
            ["/usr/bin/pmset", "-g", "batt"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout
        return "'Battery Power'" in said
    return any(
        (supply / "status").read_text().strip() == "Discharging"
        for supply in Path("/sys/class/power_supply").glob("BAT*")
    )
