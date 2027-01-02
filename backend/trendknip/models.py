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
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

import httpx

from . import disk, files, paths
from .errors import JobCancelled, JobError, Space, is_disk_full

log = logging.getLogger(__name__)

HUGGING_FACE = "https://huggingface.co"

_CHUNK = 1024 * 1024
_TIMEOUT = httpx.Timeout(30.0)
_POLL_S = 0.2


class ModelDownloadError(JobError):
    """A model could not be fetched."""

    def __init__(
        self,
        message: str,
        code: str = "model_download_failed",
        space: Space | None = None,
    ) -> None:
        super().__init__(code, message, space)


@dataclass(frozen=True)
class ModelFile:
    name: str
    url: str
    size: int
    sha256: str


@dataclass(frozen=True)
class ModelSpec:
    id: str
    kind: Literal["speech", "face", "voice"]
    files: tuple[ModelFile, ...]
    #: For a voice: what the user may do with it, and who made it.
    licence: str = ""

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


def _voice(
    model_id: str, repository: str, revision: str, files: dict[str, tuple[int, str]], licence: str
) -> ModelSpec:
    spec = _speech(model_id, repository, revision, files)
    return replace(spec, kind="voice", licence=licence)


#: Voices that read out a story, see ``trendknip.create.voices.local``. Smallest first. What the
#: licences ask is in THIRD_PARTY_NOTICES.md.
VOICE_MODELS: tuple[ModelSpec, ...] = (
    _voice(
        "voices-kitten",
        "KittenML/kitten-tts-2-mini",
        "8e89ae2a718ee4bb893c67d67657e520e6112faf",
        {
            "kitten_tts_2_mini.onnx": (
                82_711_386,
                "fa821c1cdd8f7fbfdbd5d1cae0a767673871d62696b85af7db059a9bd26b42d2",
            ),
            "vocab.json": (
                1_324,
                "b007200ac2a7973ac25c509f8346815076b9d9f33758cb0bfe4de99e2f58f851",
            ),
            "voices_en.npz": (
                5_747_328,
                "5c18573d075f53f6f218c2056dfc84ad10e976e81e23d55e5a7a6adc6e9135a4",
            ),
            "voices_nl.npz": (
                2_612_428,
                "d1862bfe3554d1c47d22dc44ed943335ba695cbbe6d5324a129365fadf22238d",
            ),
            "g2p/cmu_misaki_us.json": (
                3_418_388,
                "ae564e1a76df3501058a5ec99d135d016759c9475042fb6c3811374daee1ef04",
            ),
            "g2p/g2p_bart_en_us/config.json": (
                1_257,
                "8deb3537fb29c63cd9f20d75515ae06e4c92f1b6db0703a2d45bca95b33a53a4",
            ),
            "g2p/g2p_bart_en_us/model.safetensors": (
                3_011_692,
                "dc4a02e62d4fcb4bb4097ecf00db89b8e1a12a549a52ab6adfbba220b80a55c5",
            ),
        },
        "Apache-2.0",
    ),
    _voice(
        "voices-supertonic",
        "Supertone/supertonic-3",
        "3cadd1ee6394adea1bd021217a0e650ede09a323",
        {
            "LICENSE": (
                15_007,
                "0d944a9110fed9a9602d60e0423a272903e7bd21ab060490774efc77c2275e9f",
            ),
            "onnx/vector_estimator.onnx": (
                256_534_781,
                "883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c",
            ),
            "onnx/vocoder.onnx": (
                101_424_195,
                "085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba",
            ),
            "onnx/text_encoder.onnx": (
                36_416_150,
                "c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff",
            ),
            "onnx/duration_predictor.onnx": (
                3_700_147,
                "c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db",
            ),
            "onnx/tts.json": (
                8_253,
                "42078d3aef1cd43ab43021f3c54f47d2d75ceb4e75f627f118890128b06a0d09",
            ),
            "onnx/unicode_indexer.json": (
                277_676,
                "9bf7346e43883a81f8645c81224f786d43c5b57f3641f6e7671a7d6c493cb24f",
            ),
            "voice_styles/F1.json": (
                292_046,
                "bbdec6ee00231c2c742ad05483df5334cab3b52fda3ba38e6a07059c4563dbc2",
            ),
            "voice_styles/F2.json": (
                292_423,
                "7c722c6a72707b1a77f035d67f0d1351ba187738e06f7683e8c72b1df3477fc6",
            ),
            "voice_styles/F3.json": (
                290_794,
                "12f6ef2573baa2defa1128069cb59f203e3ab67c92af77b42df8a0e3a2f7c6ab",
            ),
            "voice_styles/F4.json": (
                291_808,
                "c2fa764c1225a76dfc3e2c73e8aa4f70d9ee48793860eb34c295fff01c2e032b",
            ),
            "voice_styles/F5.json": (
                291_479,
                "45966e73316415626cf41a7d1c6f3b4c70dbc1ba2bee5c1978ef0ce33244fc8d",
            ),
            "voice_styles/M1.json": (
                291_748,
                "e35604687f5d23694b8e91593a93eec0e4eca6c0b02bb8ed69139ab2ea6b0a5b",
            ),
            "voice_styles/M2.json": (
                292_055,
                "b76cbf62bac707c710cf0ae5aba5e31eea1a6339a9734bfae33ab98499534a50",
            ),
            "voice_styles/M3.json": (
                290_198,
                "ea1ac35ccb91b0d7ecad533a2fbd0eec10c91513d8951e3b25fbba99954e159b",
            ),
            "voice_styles/M4.json": (
                291_522,
                "ca8eefad4fcd989c9379032ff3e50738adc547eeb5e221b82593a6d7b3bac303",
            ),
            "voice_styles/M5.json": (
                291_469,
                "dd22b92740314321f8ae11c5e87f8dd60d060f15dd3a632b5adf77f471f77af2",
            ),
        },
        "OpenRAIL-M",
    ),
    _voice(
        "voices-pokka",
        "bgub/pokka",
        "1d01f1defb43f71f35869675f0dd00be3a366ed1",
        {
            "pokka-q8/model.safetensors": (
                486_576_568,
                "6283fb01fecf1e36088b493928cdfebee317fa2e717dec37798f9823c4264e90",
            ),
            "pokka-q8/config.json": (
                1_683,
                "183e9f4f1f28b9685738e921cbb7b7d7678fb9758fb85e503b3e94f42cc7807d",
            ),
            "pokka-q8/tokenizer-v5.json": (
                961_201,
                "631b948cc618319785a833f1d210b2d4c4278e7a2690cc0d559578e771036b46",
            ),
            "pokka-q8/assets/LICENSES.md": (
                1_729,
                "d5898d84283c4c819a9fd378bc82f52bda6e7d1181421c2a082b26755b1969c5",
            ),
            "pokka-q8/assets/en_us.json.gz": (
                1_347_651,
                "321b89f9cb51f374bee52c06d29a12af8bace6319266568d37c61185163f99b0",
            ),
            "pokka-q8/assets/en_gb.json.gz": (
                1_425_942,
                "d428710d59953a0025471750112ba8c60f2e9c355d6127cc3341d49097242a55",
            ),
            "pokka-q8/assets/en_pos.bin.gz": (
                1_217_674,
                "bc01b62dbef62ebc5620f0b43671598dd4b2543bba663fc7e4ff4c46a21f5327",
            ),
            "pokka-q8/voices/ATTRIBUTION.md": (
                7_961,
                "17b1ce618419fe2aa438b66138e4d65997b3bfd3c0bc01f5ea571c72f81e836a",
            ),
            "pokka-q8/voices/voices.json": (
                25_971,
                "615dabde306764eafbd84afba8a6a74f51e4f7ad661e0b83fb7453d7155beb7d",
            ),
            "pokka-q8/voices/presets/en-au-m.safetensors": (
                8_608,
                "55945123010e36f855275dfdda94ac04ca15f609497daad2ef555a25b3fef396",
            ),
            "pokka-q8/voices/presets/en-gb-f.safetensors": (
                8_608,
                "a751f195ef83bce4785d766a00def0a60134a8dc4699115de21ad01098ae3497",
            ),
            "pokka-q8/voices/presets/en-gb-m.safetensors": (
                8_608,
                "4c4d727291d330dc415f79d0b247a0d00ca6677477eb75eb9fc30677f5159f1f",
            ),
            "pokka-q8/voices/presets/en-gb-m2.safetensors": (
                8_608,
                "151a3a720d9350896836b28ef1ecafd3e61956b8bc072d43d31fbe1b6c9925b1",
            ),
            "pokka-q8/voices/presets/en-gb-m3.safetensors": (
                6_296,
                "bf5104d9a2a7984f06797330b73848f049da648324b34b21afc5704e338b7d2c",
            ),
            "pokka-q8/voices/presets/en-intl-f.safetensors": (
                8_608,
                "46e70765937a0d45d8a5e59133f45fec5f53676e48c603828c97f83a7b5c13b8",
            ),
            "pokka-q8/voices/presets/en-intl-m.safetensors": (
                8_616,
                "2882f57827e82754390c290779cac03889acde3407a97132f44e582796eab0b5",
            ),
            "pokka-q8/voices/presets/en-us-f.safetensors": (
                8_608,
                "be449ded6dae9556589dde9accdc56328596982e68df619246ee73a526fd2989",
            ),
            "pokka-q8/voices/presets/en-us-f2.safetensors": (
                8_616,
                "b47676c4fb205cb32ae8b869f8787d30d54c2ded50cd62e2a0730eb6b257ab5a",
            ),
            "pokka-q8/voices/presets/en-us-m.safetensors": (
                7_112,
                "c6087d75fbc9541d9a7697be533c83bc1f32cb2960104d879ecab9a6cdc207f5",
            ),
            "pokka-q8/voices/presets/en-us-m2.safetensors": (
                8_616,
                "602350dde103ab48ba053445220bbbf92c23f1a3854cf4f312ee56c93b738247",
            ),
            "pokka-q8/voices/presets/nl.safetensors": (
                8_592,
                "21e470b7c00ca2e3fb3f404b6dec0b0f18bc832b3d64ebe9a07fe78f78542fee",
            ),
        },
        "Apache-2.0",
    ),
)

MODELS: dict[str, ModelSpec] = {
    spec.id: spec for spec in (*SPEECH_MODELS, FACE_LANDMARKER, *VOICE_MODELS)
}


def is_installed(model_id: str) -> bool:
    spec = _spec(model_id)
    return all(_size(spec.folder / file.name) == file.size for file in spec.files)


def model_path(model_id: str) -> Path:
    """The folder of a model, or the single file of the face model."""
    spec = _spec(model_id)
    return spec.folder / spec.files[0].name if spec.kind == "face" else spec.folder


def recommend(*, memory_bytes: int, cores: int, vram_mb: int | None) -> str:
    """The best speech model that still runs comfortably on this computer.

    ``vram_mb`` is None without a usable NVIDIA card. The limits leave room for
    other programs next to what the model itself needs.
    """
    if vram_mb is not None and vram_mb >= 7_500:
        return "large-v3"
    if vram_mb is not None and vram_mb >= 3_500:
        return "large-v3-turbo"
    # It takes about 2.5 times as long as "small" on the processor and 2.3 GB, and makes
    # clearly fewer mistakes, most of all in Dutch. 16 GB is reported as a bit less.
    if cores >= 8 and memory_bytes >= 14 * 1024**3:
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
    #: In the background and by itself. It goes on after the app closed, so nothing waits for it.
    quiet: bool = False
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
    """Without what the app gets by itself, see ``create/voices/fetching.py``."""
    downloads = tuple(_downloads.values())
    return any(not download.finished.is_set() and not download.quiet for download in downloads)


def received_share(model_id: str) -> float:
    """How much of a model is there, from 0 to 1, also after the app closed in between."""
    spec = _spec(model_id)
    received = sum(min(_size(spec.partial_folder / f.name), f.size) for f in spec.files)
    return received / spec.size_bytes


def start_download(model_id: str, *, quiet: bool = False) -> tuple[Download, bool]:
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
        download = Download(spec, quiet=quiet)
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
        message = f"Could not store {spec.id}: {exc.strerror}."
        if is_disk_full(exc):
            space = disk.space_for(spec.partial_folder, spec.size_bytes - download.received)
            download.error = ModelDownloadError(message, "disk_full", space)
        else:
            download.error = ModelDownloadError(message)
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
    if space := disk.missing(partial, missing):
        message = f"Not enough disk space for {spec.id}."
        raise ModelDownloadError(message, "disk_full", space)

    with httpx.Client(timeout=_TIMEOUT, follow_redirects=True) as client:
        for file in spec.files:
            (partial / file.name).parent.mkdir(parents=True, exist_ok=True)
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
