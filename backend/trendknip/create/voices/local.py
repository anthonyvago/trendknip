"""Natural voices that the app downloads and runs on this computer. No text leaves it.

Three sets, each with a model of its own in ``trendknip.models.VOICE_MODELS``. A set reads out in
a process that stays for a minute, because loading a model takes as long as a sentence. Where
the voices come from and what their licences ask is in docs/DECISIONS.md.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import trendknip

from ... import models
from ...pipeline import ffmpeg
from ..model import Language
from .base import Times, Voice, VoiceError
from .spoken import spoken

log = logging.getLogger(__name__)

#: A scene takes a second or two, also on a slow computer not more than some tens.
TIMEOUT_S = 180
#: How long a process stays after the last text.
IDLE_S = 60
_POLL_S = 0.05
THREADS = max(1, min(4, (os.cpu_count() or 2) // 2))

_W: Literal["f"] = "f"
_M: Literal["m"] = "m"

#: Name of the voice in the model, the name that people see, and how it sounds. The names of
#: Kitten are of its makers. The other sets have numbers or the source of the recording, so those
#: names are made up, and nobody is called that.
_KITTEN_EN = (
    ("danny", "Danny", _M, "friendly", "lively", "clear"),
    ("grace", "Grace", _W, "warm", "calm"),
    ("martha", "Martha", _W, "clear", "serious"),
    ("max", "Max", _M, "energetic", "excited"),
    ("eleanor", "Eleanor", _W, "serious", "calm"),
    ("vincent", "Vincent", _M, "soft", "mysterious", "calm"),
    ("serena", "Serena", _W, "soft", "calm"),
    ("iris", "Iris", _W, "soft", "mysterious"),
    ("otis", "Otis", _M, "deep", "warm"),
    ("diana", "Diana", _W, "firm", "confident"),
    ("edith", "Edith", _W, "soft", "friendly"),
)
_KITTEN_NL = (
    ("sanne", "Sanne", _W, "friendly", "clear"),
    ("daan", "Daan", _M, "lively", "friendly"),
    ("fenna", "Fenna", _W, "lively", "clear"),
    ("bram", "Bram", _M, "deep", "calm"),
    ("joris", "Joris", _M, "lively", "casual"),
)
_SUPERTONIC = (
    ("F1", "Nora", _W, "clear", "calm"),
    ("F2", "Julia", _W, "lively", "friendly"),
    ("F3", "Clara", _W, "clear", "confident"),
    ("F4", "Ella", _W, "friendly", "casual"),
    ("F5", "Sofia", _W, "soft", "calm"),
    ("M1", "Simon", _M, "lively", "friendly"),
    ("M2", "Victor", _M, "deep", "serious"),
    ("M3", "Adam", _M, "confident", "clear"),
    ("M4", "Lucas", _M, "calm", "warm"),
    ("M5", "Robert", _M, "deep", "warm"),
)
_POKKA_EN = (
    ("en-us-f", "Amber", _W, "american", "clear", "friendly"),
    ("en-us-f2", "Hailey", _W, "american", "casual"),
    ("en-us-m", "Logan", _M, "american", "calm"),
    ("en-us-m2", "Carter", _M, "american", "deep"),
    ("en-intl-f", "Ines", _W, "american", "clear"),
    ("en-intl-m", "Hugo", _M, "american", "casual"),
    ("en-gb-f", "Poppy", _W, "british", "clear"),
    ("en-gb-m", "Oliver", _M, "british", "deep"),
    ("en-gb-m2", "George", _M, "british", "lively"),
    ("en-gb-m3", "Arthur", _M, "british", "serious"),
    ("en-au-m", "Lachlan", _M, "australian", "calm"),
)


def _voices(name: str) -> tuple[Voice, ...]:
    def make(
        key: str, shown: str, gender: Literal["f", "m"], language: Language, *rest: str
    ) -> Voice:
        accent, *styles = rest
        # Most keys are the same in both languages, and a voice has one id per language.
        return Voice(
            f"{name}:{language}/{key}", shown, language, gender, accent=accent, styles=tuple(styles)
        )

    if name == "kitten":
        return (
            *(make(k, n, g, "en", "american", *s) for k, n, g, *s in _KITTEN_EN),
            *(make(k, n, g, "nl", "", *s) for k, n, g, *s in _KITTEN_NL),
        )
    if name == "supertonic":
        return (
            *(make(k, n, g, "en", "american", *s) for k, n, g, *s in _SUPERTONIC),
            *(make(k, n, g, "nl", "", *s) for k, n, g, *s in _SUPERTONIC),
        )
    return (
        *(make(k, n, g, "en", *s) for k, n, g, *s in _POKKA_EN),
        make("nl", "Ruben", _M, "nl", "", "deep", "calm"),
    )


class LocalVoices:
    """One set. Its voices can be chosen before the set is there: it is downloaded then."""

    def __init__(self, name: str, *, needs_terms: bool = False) -> None:
        self.id = name
        self.model_id = f"voices-{name}"
        #: Its licence has rules that every user has to agree to.
        self.needs_terms = needs_terms
        self._all = _voices(name)
        self._process = _Process(name, self.model_id)

    def voices(self) -> list[Voice]:
        return list(self._all)

    def is_installed(self) -> bool:
        return models.is_installed(self.model_id)

    def say(
        self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]
    ) -> Times | None:
        if not self.is_installed():
            raise VoiceError("The voice is not downloaded.", "voice_model_missing")
        words = spoken(text, voice.language)
        if not any(c.isalnum() for word in words for c in word):
            raise VoiceError("There is nothing to say.")
        key = voice.id.partition("/")[2]
        return self._process.ask(
            {
                "words": words,
                "voice": key,
                "language": voice.language,
                "target": str(target),
            },
            cancelled,
        )

    def stop(self) -> None:
        self._process.stop()


#: The installed app has this package in a folder that an isolated Python does not search.
_START = (
    "import sys; sys.path.insert(0, sys.argv[1]);"
    "from trendknip.create.voices.reader import main; main()"
)


@dataclass
class _Running:
    process: subprocess.Popen[str]
    #: A line of the answer, or None at the end.
    answers: queue.Queue[str | None]
    errors: list[str]


class _Process:
    """Starts the reader when there is something to say, and ends it when that is long ago."""

    def __init__(self, name: str, model_id: str) -> None:
        self._name, self._model_id = name, model_id
        #: One text at a time.
        self._lock = threading.Lock()
        self._running: _Running | None = None
        self._used = 0.0

    def ask(self, question: dict[str, object], cancelled: Callable[[], bool]) -> Times | None:
        while not self._lock.acquire(timeout=_POLL_S):
            if cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
        try:
            running = self._start()
            assert running.process.stdin
            try:
                running.process.stdin.write(json.dumps(question) + "\n")
                running.process.stdin.flush()
            except OSError:
                self._fail(running)
            answer = json.loads(self._wait(running, cancelled))
            if "error" in answer:
                raise VoiceError(f"{self._name} could not say it ({answer['error']}).")
            times = answer["times"]
            return [tuple(t) if t else None for t in times] if times else None
        finally:
            self._used = time.monotonic()
            self._lock.release()

    def _wait(self, running: _Running, cancelled: Callable[[], bool]) -> str:
        until = time.monotonic() + TIMEOUT_S
        while True:
            try:
                line = running.answers.get(timeout=_POLL_S)
            except queue.Empty:
                if cancelled():
                    self._end()
                    raise ffmpeg.Cancelled("Cancelled.") from None
                if time.monotonic() > until:
                    self._end()
                    raise VoiceError(f"{self._name} takes too long.") from None
                continue
            if line is None:
                self._fail(running)
                raise AssertionError
            return line

    def _fail(self, running: _Running) -> None:
        running.process.wait(5)
        code = running.process.returncode
        # Python ends with the kind of the error. The rest can hold a path of the user.
        last = running.errors[-1].partition(":")[0].strip() if running.errors else ""
        self._end()
        raise VoiceError(f"The reader of {self._name} stopped ({code}, {last}).")

    def _start(self) -> _Running:
        if self._running and self._running.process.poll() is None:
            return self._running
        self._end()
        command = [sys.executable, "-I", "-B", "-X", "utf8", "-c", _START]
        command += [str(Path(trendknip.__file__).parents[1]), self._name]
        command += [str(models.model_path(self._model_id)), str(THREADS)]
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            # Windows: below the normal priority. Elsewhere the reader does it by itself.
            creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "RAYON_NUM_THREADS": str(THREADS), "OPENBLAS_NUM_THREADS": "1"},
        )
        running = _Running(process, queue.Queue(), [])
        for work in (_pass_on, _keep_errors):
            threading.Thread(target=work, args=(running,), daemon=True).start()
        self._running, self._used = running, time.monotonic()
        threading.Thread(target=self._watch, args=(running,), daemon=True).start()
        return running

    def _watch(self, running: _Running) -> None:
        """The models take hundreds of megabytes of memory, so they do not stay for nothing."""
        while running.process.poll() is None:
            time.sleep(1)
            if time.monotonic() - self._used > IDLE_S and self._lock.acquire(blocking=False):
                try:
                    if self._running is running and time.monotonic() - self._used > IDLE_S:
                        self._end()
                        return
                finally:
                    self._lock.release()

    def _end(self) -> None:
        running, self._running = self._running, None
        if running is None:
            return
        running.process.kill()
        running.process.wait()
        if running.process.stdin:
            try:
                running.process.stdin.close()
            except OSError:
                log.debug("The reader was gone already.")

    def stop(self) -> None:
        """Before the model is deleted, and when the app closes."""
        if running := self._running:
            running.process.kill()
        with self._lock:
            self._end()


def _pass_on(running: _Running) -> None:
    assert running.process.stdout
    with running.process.stdout as lines:
        for line in lines:
            running.answers.put(line)
    running.answers.put(None)


def _keep_errors(running: _Running) -> None:
    assert running.process.stderr
    with running.process.stderr as lines:
        for line in lines:
            running.errors.append(line)
            del running.errors[:-20]


KITTEN = LocalVoices("kitten")
SUPERTONIC = LocalVoices("supertonic", needs_terms=True)
POKKA = LocalVoices("pokka")
SETS = (KITTEN, SUPERTONIC, POKKA)


def set_of(voice_id: str) -> LocalVoices | None:
    """The set that a voice is in. None for a voice of the system."""
    name = voice_id.partition(":")[0]
    return next((one for one in SETS if one.id == name), None)
