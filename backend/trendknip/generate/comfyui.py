"""The part of ComfyUI's HTTP API that the app uses.

Nothing of an answer may end up in the log: ComfyUI repeats the description of the video,
and its errors hold paths.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Self

import httpx

from ..errors import JobCancelled, JobError
from . import workflow
from .workflow import Part

#: Listing files can take a while on a slow disk, and a busy computer answers late.
_TIMEOUT = httpx.Timeout(30.0, connect=5.0)
#: A test has a person waiting for it.
_TEST_TIMEOUT = httpx.Timeout(10.0, connect=5.0)

#: Seconds of video are a few MB. More is not one of ours.
MAX_BYTES = 1_000_000_000
_DEVICE = re.compile(r"^\w+:\d+ | : \w+$")
_SUFFIXES = (".mp4", ".webm", ".mkv", ".mov", ".png")

State = Literal["waiting", "working", "done", "failed", "cancelled"]
_STATES: dict[str, State] = {
    "pending": "waiting",
    "in_progress": "working",
    "completed": "done",
    "failed": "failed",
    "cancelled": "cancelled",
}


class ComfyError(JobError):
    """``code`` is one of the codes in docs/API.md."""


@dataclass(frozen=True)
class RemoteJob:
    state: State
    #: For a job that failed.
    error_code: str | None = None
    #: For a job that is done: what to ask for, per node that made something.
    files: dict[str, dict[str, str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Check:
    version: str
    device: str
    #: Names of files the user still has to download.
    missing: list[str]


class ComfyUI:
    """Blocking, for worker threads. Use it in a ``with`` block."""

    def __init__(self, server: str, *, testing: bool = False) -> None:
        # No proxy and no redirects: the description is for this server only.
        self._http = httpx.Client(
            base_url=f"{server}/api",
            timeout=_TEST_TIMEOUT if testing else _TIMEOUT,
            follow_redirects=False,
            trust_env=False,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._http.close()

    # -- calls -------------------------------------------------------------

    def check(self) -> Check:
        """Whether videos can be made there."""
        stats = self._json("GET", "/system_stats")
        try:
            version = str(stats["system"]["comfyui_version"])
            # Such as "cuda:0 AMD Radeon RX 6950 XT : native".
            device = _DEVICE.sub("", str(stats["devices"][0]["name"])).strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise _odd() from exc
        # Older versions have no API for jobs, or cannot make video.
        known = self._send("GET", "/jobs", params={"limit": 1}).status_code == 200
        if not known or not all(self._node(name) for name in workflow.NEEDED_NODES):
            raise ComfyError("comfyui_too_old", "This version of ComfyUI is too old.")
        found = self._find_files()
        missing = [workflow.FILES[part].name for part in workflow.PARTS if part not in found]
        return Check(version, device, missing)

    def files(self) -> dict[Part, str]:
        """The names of the model files. Raises when one is missing."""
        found = self._find_files()
        if len(found) < len(workflow.PARTS):
            raise ComfyError("comfyui_files_missing", "ComfyUI does not have every model file.")
        return found

    def submit(self, work: dict[str, Any], job_id: str) -> None:
        response = self._send("POST", "/prompt", json={"prompt": work, "prompt_id": job_id})
        if response.status_code == 400:
            raise ComfyError("comfyui_refused", "ComfyUI refused the workflow.")
        answer = self._decode(response)
        if answer.get("prompt_id") != job_id:
            # The job could not be found again, or be cancelled.
            raise ComfyError("comfyui_too_old", "ComfyUI chose its own ID.")

    def job(self, job_id: str) -> RemoteJob | None:
        """None when ComfyUI does not know it, for example after it was started again."""
        response = self._send("GET", f"/jobs/{job_id}")
        if response.status_code == 404:
            return None
        answer = self._decode(response)
        state = _STATES.get(str(answer.get("status")))
        if state is None:
            raise _odd()
        if state == "failed":
            return RemoteJob(state, _error_code(answer.get("execution_error")))
        return RemoteJob(state, files=_files_in(answer) if state == "done" else {})

    def cancel(self, job_id: str) -> None:
        """Stop this job, and nothing else that ComfyUI is doing."""
        self._send("POST", f"/jobs/{job_id}/cancel", json={})

    def free(self) -> None:
        """Let go of the memory of the graphics card, for other programs on that computer."""
        self._send("POST", "/free", json={"unload_models": True, "free_memory": True})

    def download(
        self, file: dict[str, str], target: Path, *, cancelled: Callable[[], bool]
    ) -> None:
        try:
            with (
                self._http.stream("GET", "/view", params=file) as response,
                target.open("wb") as out,
            ):
                if response.status_code != 200:
                    raise ComfyError("comfyui_no_video", "The file is gone.")
                size = 0
                for chunk in response.iter_bytes():
                    if cancelled():
                        raise JobCancelled("Cancelled during the download.")
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ComfyError("comfyui_no_video", "This file is too large.")
                    out.write(chunk)
        except httpx.HTTPError as exc:
            raise _unreachable(exc) from exc

    # -- details -----------------------------------------------------------

    def _find_files(self) -> dict[Part, str]:
        found: dict[Part, str] = {}
        for part, file in workflow.FILES.items():
            if name := workflow.choose(part, self._options(file.node, file.field)):
                found[part] = name
        return found

    def _options(self, node: str, field: str) -> list[str]:
        """The files a node can load."""
        try:
            options = self._node(node)["input"]["required"][field]
            # A list, or in the newer notation the word COMBO with the list after it.
            names = options[0] if isinstance(options[0], list) else options[1]["options"]
            return [str(name) for name in names]
        except (KeyError, IndexError, TypeError):
            return []

    def _node(self, name: str) -> dict[str, Any]:
        found = self._json("GET", f"/object_info/{name}").get(name)
        return found if isinstance(found, dict) else {}

    def _json(self, method: str, path: str) -> dict[str, Any]:
        return self._decode(self._send(method, path))

    def _decode(self, response: httpx.Response) -> dict[str, Any]:
        if response.status_code != 200:
            raise _odd()
        try:
            answer = response.json()
        except ValueError as exc:
            raise _odd() from exc
        if not isinstance(answer, dict):
            raise _odd()
        return answer

    def _send(self, method: str, path: str, **options: Any) -> httpx.Response:
        try:
            return self._http.request(method, path, **options)
        except httpx.HTTPError as exc:
            raise _unreachable(exc) from exc


def _unreachable(exc: httpx.HTTPError) -> ComfyError:
    return ComfyError("comfyui_unreachable", f"ComfyUI is unreachable ({type(exc).__name__}).")


def _odd() -> ComfyError:
    return ComfyError("comfyui_odd", "This is not an answer of ComfyUI.")


def _error_code(error: Any) -> str:
    """Too little memory is the one failure the user can do something about in the app."""
    text = str(error).lower()
    if "outofmemory" in text or "out of memory" in text:
        return "comfyui_memory"
    return "comfyui_failed"


def _files_in(job: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Where the results are, in the answer about a finished job.

    The key above the list of files differs between versions.
    """
    found: dict[str, dict[str, str]] = {}
    outputs = job.get("outputs")
    for name, node in outputs.items() if isinstance(outputs, dict) else ():
        for items in node.values() if isinstance(node, dict) else ():
            for item in items if isinstance(items, list) else ():
                if isinstance(item, dict) and str(item.get("filename")).lower().endswith(_SUFFIXES):
                    found.setdefault(
                        name,
                        {
                            "filename": str(item["filename"]),
                            "subfolder": str(item.get("subfolder") or ""),
                            "type": str(item.get("type") or "output"),
                        },
                    )
    return found
