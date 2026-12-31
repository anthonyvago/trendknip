"""Download and storage of speech and face models.

Models are too large for the installer, so the app fetches them on demand. Every
file is pinned to a revision with a size and a SHA-256. That makes the size known
beforehand, and a changed or damaged file never reaches the native code that
parses it.

A model lives in ``models/<id>/``. The folder appears only when every file is
complete and verified; until then the files are in ``models/.partial/<id>/``,
where the next attempt continues.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import httpx

from . import files, paths
from .errors import JobCancelled, JobError, is_disk_full

log = logging.getLogger(__name__)

HUGGING_FACE = "https://huggingface.co"

_CHUNK = 1024 * 1024
_TIMEOUT = httpx.Timeout(30.0)
_POLL_S = 0.2


class ModelDownloadError(JobError):
    """A model could not be fetched."""

    def __init__(self, message: str, code: str = "model_download_failed") -> None:
        super().__init__(code, message)


@dataclass(frozen=True)
class ModelFile:
    name: str
    url: str
    size: int
    sha256: str


@dataclass(frozen=True)
class ModelSpec:
    id: str
    kind: Literal["speech", "face"]
    files: tuple[ModelFile, ...]

    @property
    def size_bytes(self) -> int:
        return sum(file.size for file in self.files)

    @property
    def folder(self) -> Path:
        return paths.models_dir() / self.id

    @property
    def partial_folder(self) -> Path:
        return paths.models_dir() / ".partial" / self.id


def _speech(
    model_id: str, repository: str, revision: str, files: dict[str, tuple[int, str]]
) -> ModelSpec:
    return ModelSpec(
        id=model_id,
        kind="speech",
        files=tuple(
            ModelFile(name, f"{HUGGING_FACE}/{repository}/resolve/{revision}/{name}", size, sha256)
            for name, (size, sha256) in files.items()
        ),
    )


def metal_id(model_id: str) -> str:
    """The files of a speech model for the graphics chip of a Mac."""
    return f"{model_id}-metal"


# Files that several models share.
_TOKENIZER = (2_203_239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab")
_VOCABULARY = (459_861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913")
_VOCABULARY_V3 = (1_068_114, "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1")
_PREPROCESSOR_V3 = (340, "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711")

#: Smallest first. All repositories are MIT licensed.
SPEECH_MODELS: tuple[ModelSpec, ...] = (
    _speech(
        "tiny",
        "Systran/faster-whisper-tiny",
        "d90ca5fe260221311c53c58e660288d3deb8d356",
        {
            "config.json": (
                2_249,
                "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
            ),
            "tokenizer.json": _TOKENIZER,
            "vocabulary.txt": _VOCABULARY,
            "model.bin": (
                75_538_270,
                "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
            ),
        },
    ),
    _speech(
        "base",
        "Systran/faster-whisper-base",
        "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
        {
            "config.json": (
                2_309,
                "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
            ),
            "tokenizer.json": _TOKENIZER,
            "vocabulary.txt": _VOCABULARY,
            "model.bin": (
                145_217_532,
                "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
            ),
        },
    ),
    _speech(
        "small",
        "Systran/faster-whisper-small",
        "536b0662742c02347bc0e980a01041f333bce120",
        {
            "config.json": (
                2_370,
                "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
            ),
            "tokenizer.json": _TOKENIZER,
            "vocabulary.txt": _VOCABULARY,
            "model.bin": (
                483_546_902,
                "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
            ),
        },
    ),
    _speech(
        "medium",
        "Systran/faster-whisper-medium",
        "08e178d48790749d25932bbc082711ddcfdfbc4f",
        {
            "config.json": (
                2_257,
                "3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807",
            ),
            "tokenizer.json": _TOKENIZER,
            "vocabulary.txt": _VOCABULARY,
            "model.bin": (
                1_527_906_378,
                "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae",
            ),
        },
    ),
    # The repository the faster-whisper package itself uses for this model.
    _speech(
        "large-v3-turbo",
        "dropbox-dash/faster-whisper-large-v3-turbo",
        "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
        {
            "config.json": (
                2_263,
                "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
            ),
            "preprocessor_config.json": _PREPROCESSOR_V3,
            "tokenizer.json": (
                2_710_337,
                "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd",
            ),
            "vocabulary.json": _VOCABULARY_V3,
            "model.bin": (
                1_617_884_929,
                "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
            ),
        },
    ),
    _speech(
        "large-v3",
        "Systran/faster-whisper-large-v3",
        "edaa852ec7e145841d8ffdb056a99866b5f0a478",
        {
            "config.json": (
                2_394,
                "a9306624f5ec14270a014b647e5c316b6e03a662c369758d1b90697a7b0655b9",
            ),
            "preprocessor_config.json": _PREPROCESSOR_V3,
            "tokenizer.json": (
                2_480_617,
                "6d8cbd7cd0d8d5815e478dac67b85a26bbe77c1f5e0c6d76d1ce2abc0e5f21ca",
            ),
            "vocabulary.json": _VOCABULARY_V3,
            "model.bin": (
                3_087_284_237,
                "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1",
            ),
        },
    ),
)

#: The same models for whisper.cpp, which reads another kind of file (MIT licensed).
METAL_MODELS: tuple[ModelSpec, ...] = tuple(
    ModelSpec(
        id=metal_id(model_id),
        kind="speech",
        files=(
            ModelFile(
                "model.bin",
                f"{HUGGING_FACE}/ggerganov/whisper.cpp/resolve/"
                f"5359861c739e955e79d9a303bcbc70fb988958b1/ggml-{model_id}.bin",
                size,
                sha256,
            ),
        ),
    )
    for model_id, size, sha256 in (
        (
            "tiny",
            77_691_713,
            "be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21",
        ),
        (
            "base",
            147_951_465,
            "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe",
        ),
        (
            "small",
            487_601_967,
            "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b",
        ),
        (
            "medium",
            1_533_763_059,
            "6c14d5adee5f86394037b4e4e8b59f1673b6cee10e3cf0b11bbdbee79c156208",
        ),
        (
            "large-v3-turbo",
            1_624_555_275,
            "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69",
        ),
        (
            "large-v3",
            3_095_033_483,
            "64d182b440b98d5203c4f9bd541544d84c605196c4f7b845dfa11fb23594d1e2",
        ),
    )
)

FACE_LANDMARKER = ModelSpec(
    id="face_landmarker",
    kind="face",
    files=(
        ModelFile(
            name="face_landmarker.task",
            url=(
                "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                "face_landmarker/float16/1/face_landmarker.task"
            ),
            size=3_758_596,
            sha256="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
        ),
    ),
)

MODELS: dict[str, ModelSpec] = {
    spec.id: spec for spec in (*SPEECH_MODELS, *METAL_MODELS, FACE_LANDMARKER)
}


def is_installed(model_id: str) -> bool:
    spec = _spec(model_id)
    return all(_size(spec.folder / file.name) == file.size for file in spec.files)


def model_path(model_id: str) -> Path:
    """The folder of a speech model, or the single file of the face model."""
    spec = _spec(model_id)
    return spec.folder if spec.kind == "speech" else spec.folder / spec.files[0].name


def recommend(*, memory_bytes: int, cores: int, vram_mb: int | None) -> str:
    """The best speech model that still runs comfortably on this computer.

    ``vram_mb`` is None without a usable NVIDIA card. The limits leave room for
    other programs next to what the model itself needs.
    """
    if vram_mb is not None and vram_mb >= 7_500:
        return "large-v3"
    if vram_mb is not None and vram_mb >= 3_500:
        return "large-v3-turbo"
    if cores >= 4 and memory_bytes >= 6 * 1024**3:
        return "small"
    return "base"


# --------------------------------------------------------------------------
# Downloads
# --------------------------------------------------------------------------


@dataclass
class Download:
    spec: ModelSpec
    received: int = 0
    error: ModelDownloadError | None = None
    cancel: threading.Event = field(default_factory=threading.Event)
    finished: threading.Event = field(default_factory=threading.Event)

    @property
    def progress(self) -> float:
        return self.received / self.spec.size_bytes


_downloads: dict[str, Download] = {}
_lock = threading.Lock()


def current_download(model_id: str) -> Download | None:
    """The running download of a model, or the last one if it failed."""
    return _downloads.get(model_id)


def is_downloading() -> bool:
    return any(not download.finished.is_set() for download in tuple(_downloads.values()))


def start_download(model_id: str) -> tuple[Download, bool]:
    """Start a download, or join the one that is running.

    Returns the download and whether this call started it.
    """
    spec = _spec(model_id)
    with _lock:
        running = _downloads.get(model_id)
        if running is not None and not running.finished.is_set():
            if not running.cancel.is_set():
                return running, False
            # The old thread still has the files open.
            running.finished.wait()
        download = Download(spec)
        _downloads[model_id] = download
    # A daemon thread: closing the app must not wait for gigabytes.
    threading.Thread(
        target=_run, args=(download,), name=f"download-{model_id}", daemon=True
    ).start()
    return download, True


def ensure(
    model_id: str,
    *,
    on_progress: Callable[[float], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Return the path of a model, downloading it first when it is missing."""
    if is_installed(model_id):
        return model_path(model_id)

    download, started_here = start_download(model_id)
    while not download.finished.wait(_POLL_S):
        if cancelled is not None and cancelled():
            if started_here:
                download.cancel.set()
            raise JobCancelled("The model download was cancelled.")
        if on_progress is not None:
            on_progress(download.progress)

    if download.error is not None:
        raise download.error
    if download.cancel.is_set():
        raise ModelDownloadError(f"The download of {model_id} was stopped.")
    return model_path(model_id)


def remove(model_id: str) -> None:
    """Delete a model, or stop its download and delete what was received."""
    spec = _spec(model_id)
    with _lock:
        download = _downloads.pop(model_id, None)
    if download is not None:
        download.cancel.set()
        download.finished.wait()
    shutil.rmtree(spec.partial_folder, ignore_errors=True)
    if spec.folder.exists():
        shutil.rmtree(spec.folder)


def _run(download: Download) -> None:
    spec = download.spec
    try:
        _fetch_all(download)
        log.info("Downloaded model %s.", spec.id)
    except JobCancelled:
        log.info("Download of model %s stopped.", spec.id)
    except ModelDownloadError as exc:
        download.error = exc
    except httpx.HTTPError as exc:
        download.error = ModelDownloadError(f"Could not download {spec.id}: {type(exc).__name__}.")
    except OSError as exc:
        code = "disk_full" if is_disk_full(exc) else "model_download_failed"
        download.error = ModelDownloadError(f"Could not store {spec.id}: {exc.strerror}.", code)
    except Exception as exc:
        log.exception("Download of model %s failed.", spec.id)
        download.error = ModelDownloadError(f"Could not download {spec.id}: {type(exc).__name__}.")

    if download.error is not None:
        log.warning("%s", download.error)
    else:
        _forget(download)
    download.finished.set()


def _forget(download: Download) -> None:
    if _downloads.get(download.spec.id) is download:
        _downloads.pop(download.spec.id, None)


def _fetch_all(download: Download) -> None:
    spec = download.spec
    if is_installed(spec.id):  # another thread finished it a moment ago
        return
    partial = spec.partial_folder
    partial.mkdir(parents=True, exist_ok=True)

    missing = spec.size_bytes - sum(_size(partial / file.name) for file in spec.files)
    if shutil.disk_usage(partial).free < missing:
        raise ModelDownloadError(f"Not enough disk space for {spec.id}.", "disk_full")

    with httpx.Client(timeout=_TIMEOUT, follow_redirects=True) as client:
        for file in spec.files:
            _fetch(client, file, partial / file.name, download)

    shutil.rmtree(spec.folder, ignore_errors=True)
    files.replace(partial, spec.folder)


def _fetch(client: httpx.Client, file: ModelFile, target: Path, download: Download) -> None:
    """Fetch one file, continuing where an earlier attempt stopped."""
    before = download.received
    if _size(target) > file.size:
        target.unlink()

    with target.open("a+b") as handle:
        handle.seek(0)
        digest = hashlib.sha256()
        while chunk := handle.read(_CHUNK):
            _stop_if_cancelled(download)
            digest.update(chunk)
        have = handle.tell()
        download.received = before + have

        if have < file.size:
            # No compression: the size and the range refer to the plain file.
            headers = {"Accept-Encoding": "identity"}
            if have:
                headers["Range"] = f"bytes={have}-"
            with client.stream("GET", file.url, headers=headers) as response:
                response.raise_for_status()
                if have and response.status_code != httpx.codes.PARTIAL_CONTENT:
                    handle.truncate(0)
                    digest = hashlib.sha256()
                    have = 0
                for chunk in response.iter_bytes(_CHUNK):
                    _stop_if_cancelled(download)
                    have += len(chunk)
                    if have > file.size:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    download.received = before + have

    if have < file.size:
        raise ModelDownloadError(f"The connection closed before {file.name} was complete.")
    if have > file.size or digest.hexdigest() != file.sha256:
        target.unlink()
        raise ModelDownloadError(f"{file.name} is not the expected file; its checksum is wrong.")


def _stop_if_cancelled(download: Download) -> None:
    if download.cancel.is_set():
        raise JobCancelled("The model download was cancelled.")


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _spec(model_id: str) -> ModelSpec:
    spec = MODELS.get(model_id)
    if spec is None:
        raise JobError("model_missing", f"There is no model called {model_id!r}.")
    return spec
