"""The voices of macOS and Windows themselves. They need no download and no internet.

They are clear, but on most computers not natural. Both systems offer better ones that the
user installs in the settings of the system; see docs/MANUAL.md.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import time
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import cast

from ...pipeline import ffmpeg
from ..model import Language
from .base import Voice, VoiceError

log = logging.getLogger(__name__)

PREFIX = "system"
#: A scene takes a second or two.
TIMEOUT_S = 120
_POLL_S = 0.1

#: Voices of macOS for fun, and those that sound like a machine on purpose.
_NOT_SERIOUS = re.compile(
    r"(?:Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Deranged|Eddy|Flo|Fred|Good News|"
    r"Grandma|Grandpa|Hysterical|Jester|Junior|Kathy|Organ|Pipe Organ|Princess|Ralph|Reed|"
    r"Rocko|Sandy|Shelley|Superstar|Trinoids|Whisper|Wobble|Zarvox)\b"
)
_MAC_LINE = re.compile(r"^(?P<name>.+?)\s+(?P<language>[a-z]{2})[_-](?P<country>[A-Z]{2})\s+#")

#: Runs in the PowerShell that every Windows has. The question comes as JSON on the input, so
#: nothing of the text is ever part of a command. It holds no double quotes, which Windows would
#: read as part of the command line, and does not touch the console, which may not be there.
_POWERSHELL = r"""
$ErrorActionPreference = 'Stop'
$utf8 = New-Object Text.UTF8Encoding($false)
$in = New-Object IO.StreamReader([Console]::OpenStandardInput(), $utf8)
$ask = $in.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
$speaker = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$all = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
if ($ask.what -eq 'list') {
    $found = @($all | ForEach-Object { @{ id = $_.Id; name = $_.DisplayName
        language = $_.Language; gender = [string]$_.Gender } })
    $answer = $utf8.GetBytes((ConvertTo-Json -Compress -InputObject $found))
    $out = [Console]::OpenStandardOutput()
    $out.Write($answer, 0, $answer.Length)
    $out.Flush()
    exit 0
}
$speaker.Voice = $all | Where-Object { $_.Id -eq $ask.voice } | Select-Object -First 1
$wait = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$task = $wait.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke(
    $null, @($speaker.SynthesizeTextToStreamAsync($ask.text)))
$sound = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result)
$file = [IO.File]::Create($ask.target)
$sound.CopyTo($file)
$file.Dispose()
"""


class SystemVoices:
    id = PREFIX

    def voices(self) -> list[Voice]:
        if sys.platform == "darwin":
            return _mac_voices()
        if sys.platform == "win32":
            return _windows_voices()
        return []

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        own_id = voice.id.removeprefix(f"{PREFIX}:")
        if sys.platform == "darwin":
            # The text goes through the input, and so does one that starts with a dash.
            command = ["say", "-v", own_id, "-o", str(target)]
            _run([*command, "--data-format=LEI16@22050", "-f", "-"], text, cancelled)
        elif sys.platform == "win32":
            question = {"what": "say", "voice": own_id, "text": text, "target": str(target)}
            _run(_powershell(), json.dumps(question), cancelled)
        else:
            raise VoiceError("This system has no voice.")
        if not target.is_file() or not target.stat().st_size:
            raise VoiceError("The voice of the system wrote nothing.")


def _powershell() -> list[str]:
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _POWERSHELL]


def _run(command: list[str], question: str, cancelled: Callable[[], bool] = lambda: False) -> str:
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as exc:
        raise VoiceError(f"The voice of the system cannot start ({type(exc).__name__}).") from exc
    given: bytes | None = question.encode("utf-8")
    end = time.monotonic() + TIMEOUT_S
    try:
        while True:
            try:
                output, _ = process.communicate(given, timeout=_POLL_S)
                break
            except subprocess.TimeoutExpired:
                given = None
                if cancelled():
                    raise ffmpeg.Cancelled("Cancelled.") from None
                if time.monotonic() > end:
                    raise VoiceError("The voice of the system does not answer.") from None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    if process.returncode:
        raise VoiceError(f"The voice of the system stopped with code {process.returncode}.")
    return output.decode("utf-8", errors="replace")


@lru_cache(maxsize=1)
def _listed(minute: int) -> str:
    """Once a minute: a user can install a voice while the app is open."""
    del minute
    if sys.platform == "darwin":
        return _run(["say", "-v", "?"], "")
    return _run(_powershell(), json.dumps({"what": "list"}))


def _list() -> str:
    try:
        return _listed(int(time.monotonic() // 60))
    except VoiceError as exc:
        log.warning("No voices of the system: %s", exc)
        return ""


def _mac_voices() -> list[Voice]:
    return parse_mac(_list())


def _windows_voices() -> list[Voice]:
    return parse_windows(_list())


def parse_mac(text: str) -> list[Voice]:
    """The answer of ``say -v ?``, with one voice per line."""
    found: list[tuple[int, Voice]] = []
    for line in text.splitlines():
        match = _MAC_LINE.match(line)
        if not match or match["language"] not in ("en", "nl"):
            continue
        name = match["name"].strip()
        if _NOT_SERIOUS.match(name):
            continue
        quality = 0 if "(Premium)" in name else 1 if "(Enhanced)" in name else 2
        # The accent that most viewers know goes first.
        order = quality * 10 + (match["country"] not in ("US", "NL"))
        language = cast(Language, match["language"])
        found.append((order, Voice(f"{PREFIX}:{name}", name, language)))
    return [voice for _, voice in sorted(found, key=lambda item: item[0])]


def parse_windows(text: str) -> list[Voice]:
    try:
        given = json.loads(text or "[]")
    except ValueError:
        return []
    found: list[tuple[int, Voice]] = []
    for item in given if isinstance(given, list) else [given]:
        language, _, country = str(item.get("language", "")).partition("-")
        if language not in ("en", "nl"):
            continue
        name = str(item["name"]).removeprefix("Microsoft ")
        gender = {"Female": "f", "Male": "m"}.get(str(item.get("gender")), "")
        order = ("Natural" not in name) * 10 + (country not in ("US", "NL"))
        voice = Voice(f"{PREFIX}:{item['id']}", name, cast(Language, language), gender)  # type: ignore[arg-type]
        found.append((order, voice))
    return [voice for _, voice in sorted(found, key=lambda item: item[0])]
