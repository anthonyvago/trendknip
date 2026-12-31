"""Speech for tests, so no recording of a real voice is needed."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest


def say(text: str, target: Path) -> None:
    """Speak with espeak-ng, or else with the voice of macOS or Windows."""
    if shutil.which("espeak-ng"):
        command = ["espeak-ng", "-v", "en-us", "-s", "150", "-w", str(target), text]
    elif sys.platform == "darwin":
        command = ["say", "-r", "160", "--data-format=LEI16@22050", "-o", str(target), text]
    elif sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Speech;"
            "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            f"$voice.SetOutputToWaveFile('{target}');"
            "$voice.Speak([Console]::In.ReadToEnd()); $voice.Dispose()"
        )
        command = ["powershell", "-NoProfile", "-Command", script]
    else:
        pytest.skip("espeak-ng is not installed.")
    subprocess.run(command, input=text, text=True, check=True)
