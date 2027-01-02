"""A small ComfyUI for tests, on a real local port.

Its answers have the shape that ComfyUI 0.50.0 gave when it was tried out. A job goes on only
when a test says so, or by itself with ``automatic``.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Self
from urllib.parse import parse_qs, urlsplit

MODEL = "wan2.2_ti2v_5B_fp16.safetensors"
TEXT = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
VAE = "wan2.2_vae.safetensors"

#: What ComfyUI writes in the file itself.
SECRET_IN_FILE = "the-whole-workflow-with-the-description"

Answer = tuple[int, Any]


def _video(width: int, height: int, seconds: float) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "made.mp4"
        picture = f"testsrc2=size={width}x{height}:rate=24:duration={seconds}"
        subprocess.run(
            [
                *("ffmpeg", "-v", "error", "-f", "lavfi", "-i", picture),
                *("-metadata", f"comment={SECRET_IN_FILE}", "-c:v", "libx264"),
                *("-preset", "ultrafast", "-pix_fmt", "yuv420p", str(file)),
            ],
            check=True,
        )
        return file.read_bytes()


def _picture(name: str) -> bytes:
    """Another colour for every name."""
    color = f"0x{zlib.crc32(name.encode()) & 0xFFFFFF:06x}"
    source = f"gradients=size=960x960:c0={color}:c1=white:duration=1"
    return subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-frames:v", "1"),
            *("-metadata", f"comment={SECRET_IN_FILE}", "-c:v", "png", "-f", "image2pipe", "-"),
        ],
        check=True,
        capture_output=True,
    ).stdout


class FakeComfyUI:
    def __init__(self, *, automatic: bool = False, port: int = 0) -> None:
        self.automatic = automatic
        self.files = {"UNETLoader": [MODEL], "CLIPLoader": [TEXT], "VAELoader": [VAE]}
        self.nodes = {"Wan22ImageToVideoLatent", "CreateVideo", "SaveVideo"}
        #: Status per job, in the words of ComfyUI.
        self.jobs: dict[str, str] = {}
        self.work: dict[str, dict[str, Any]] = {}
        self.errors: dict[str, dict[str, str]] = {}
        self.calls: list[str] = []
        self.has_jobs = True
        #: Takes the job, and then breaks the connection instead of answering.
        self.drop_next_answer = False
        #: Answers nothing but errors, like a proxy in front of a computer that is off.
        self.silent = False
        self.file: bytes | None = None
        self._asked: dict[str, int] = {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _answer(self) -> None:
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                body = json.loads(raw) if raw else None
                status, answer = fake.handle(self.command, self.path, body)
                if status == 0:
                    self.close_connection = True
                    return
                data = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _answer

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_port}"

    def __enter__(self) -> Self:
        threading.Thread(target=self._server.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    # -- for tests ---------------------------------------------------------

    def only_job(self) -> str:
        (job,) = self.jobs
        return job

    def fail(self, job: str, kind: str, message: str) -> None:
        self.errors[job] = {"exception_type": kind, "exception_message": message}
        self.jobs[job] = "failed"

    # -- answers -----------------------------------------------------------

    def handle(self, method: str, address: str, body: Any) -> Answer:
        parts = urlsplit(address)
        path = parts.path.removeprefix("/api")
        self.calls.append(f"{method} {path}")
        if self.silent:
            return 502, {}
        match [method, *path.strip("/").split("/")]:
            case ["GET", "system_stats"]:
                card = {"name": "cuda:0 AMD Radeon RX 6950 XT : native", "vram_total": 17163091968}
                return 200, {"system": {"comfyui_version": "0.50.0"}, "devices": [card]}
            case ["GET", "object_info", node]:
                return 200, self._describe(node)
            case ["GET", "jobs"]:
                return (200, {"jobs": []}) if self.has_jobs else (404, {})
            case ["GET", "jobs", job]:
                return self._job(job)
            case ["POST", "jobs", job, "cancel"]:
                active = self.jobs.get(job) in ("pending", "in_progress")
                if active:
                    self.jobs[job] = "cancelled"
                return 200, {"cancelled": active}
            case ["POST", "prompt"]:
                self.jobs[body["prompt_id"]] = "pending"
                self.work[body["prompt_id"]] = body["prompt"]
                if self.drop_next_answer:
                    self.drop_next_answer = False
                    return 0, None
                return 200, {"prompt_id": body["prompt_id"], "number": 0, "node_errors": {}}
            case ["POST", "free"]:
                return 200, b""
            case ["GET", "view"]:
                return self._view(parse_qs(parts.query))
        return 404, {}

    def _describe(self, node: str) -> dict[str, Any]:
        fields = {"UNETLoader": "unet_name", "CLIPLoader": "clip_name", "VAELoader": "vae_name"}
        if node in fields:
            return {node: {"input": {"required": {fields[node]: [self.files[node]]}}}}
        return {node: {"input": {}}} if node in self.nodes else {}

    def _job(self, job: str) -> Answer:
        if job not in self.jobs:
            return 404, {"error": "Job not found"}
        if self.automatic:
            asked = self._asked[job] = self._asked.get(job, 0) + 1
            if self.jobs[job] in ("pending", "in_progress"):
                wanted = self.work[job].get("wanted") or self.work[job]["wanted-1"]
                text = wanted["inputs"]["text"]
                if "geheugen" in text and asked > 1:
                    self.fail(job, "torch.OutOfMemoryError", "HIP out of memory.")
                elif "traag" in text:
                    self.jobs[job] = "in_progress"
                else:
                    self.jobs[job] = "in_progress" if asked < 4 else "completed"
        answer: dict[str, Any] = {"id": job, "status": self.jobs[job], "outputs": {}}
        if answer["status"] == "failed":
            answer["execution_error"] = self.errors[job]
        if answer["status"] == "completed":
            for name, node in self.work[job].items():
                if node["class_type"] == "SaveVideo":
                    made = {"filename": f"{job}.mp4", "subfolder": "trendknip", "type": "output"}
                    answer["outputs"][name] = {"images": [made], "animated": [True]}
                if node["class_type"] == "PreviewImage":
                    made = {"filename": f"{job}_{name}.png", "subfolder": "", "type": "temp"}
                    answer["outputs"][name] = {"images": [made]}
        return 200, answer

    def _view(self, query: dict[str, list[str]]) -> Answer:
        name = query["filename"][0]
        if name.endswith(".png"):
            return 200, _picture(name) if query["type"] == ["temp"] else b""
        job = name.removesuffix(".mp4")
        if self.jobs.get(job) != "completed" or query["subfolder"] != ["trendknip"]:
            return 404, b""
        if self.file is not None:
            return 200, self.file
        size = self.work[job]["empty"]["inputs"]
        return 200, _video(size["width"], size["height"], size["length"] / 24)
