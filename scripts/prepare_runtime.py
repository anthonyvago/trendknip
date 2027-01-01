"""Collect everything the desktop app needs at runtime into src-tauri/resources.

    python/    a portable Python with the locked packages
    backend/   the TrendKnip backend source
    ffmpeg/    static ffmpeg and ffprobe
    licenses/  licence texts of what is shipped; collect_licenses.py adds npm and Rust

A portable Python rather than PyInstaller, see SPECIFICATION.md, 4.2. Runs on the
platform it builds for and needs only the standard library plus ``uv``.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

import find_telemetry
import list_macho

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "src-tauri" / "resources"
CACHE = ROOT / "build" / "downloads"

#: platform -> (suffix in pins.env, python-build-standalone target)
TARGETS = {
    ("Darwin", "arm64"): ("MACOS_ARM64", "aarch64-apple-darwin"),
    ("Windows", "AMD64"): ("WINDOWS_X64", "x86_64-pc-windows-msvc"),
    ("Linux", "x86_64"): ("LINUX_X64", "x86_64-unknown-linux-gnu"),
}

#: The same files GitHub serves; the second address is the mirror of the project.
PYTHON_MIRRORS = (
    "https://github.com/astral-sh/python-build-standalone/releases/download",
    "https://releases.astral.sh/github/python-build-standalone/releases/download",
)

#: Windows allows 259 characters in a path. In front of a file in the resources come
#: C:\Users\<name>\AppData\Local\TrendKnip\resources\, 64 with the 20 characters a
#: user name can have, or the folder of the build. Checked on every platform.
MAX_PATH_LENGTH = 180

IS_WINDOWS = os.name == "nt"
EXE = ".exe" if IS_WINDOWS else ""


def step(message: str) -> None:
    print(f"==> {message}", flush=True)


def read_pins() -> dict[str, str]:
    lines = (ROOT / "scripts" / "pins.env").read_text(encoding="utf-8").splitlines()
    return dict(
        line.split("=", 1) for line in lines if line.strip() and not line.startswith("#")
    )


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def fetch(urls: list[str], expected: str) -> Path:
    """Download into the cache. Cached files are verified again before use."""
    target = CACHE / f"{expected[:16]}-{urls[0].rsplit('/', 1)[-1]}"
    if target.exists() and sha256(target) == expected:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)

    partial = target.with_name(target.name + ".part")
    for index, url in enumerate(urls):
        step(f"Downloading {url}")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "trendknip-build"})
            with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
                shutil.copyfileobj(response, out)
            break
        except OSError as error:
            if index == len(urls) - 1:
                raise SystemExit(f"Download failed: {error}") from error
            print(f"    {error}; trying the mirror")

    actual = sha256(partial)
    if actual != expected:
        partial.unlink()
        raise SystemExit(f"SHA-256 mismatch for {urls[0]}\n  expected {expected}\n  received {actual}")
    partial.replace(target)
    return target


def install_python(pins: dict[str, str], suffix: str, triple: str) -> Path:
    version, release = pins["PYTHON_VERSION"], pins["PYTHON_RELEASE"]
    name = f"cpython-{version}+{release}-{triple}-install_only_stripped.tar.gz"
    archive = fetch(
        [f"{mirror}/{release}/{name}" for mirror in PYTHON_MIRRORS],
        pins[f"PYTHON_SHA256_{suffix}"],
    )
    step(f"Unpacking Python {version}")
    with tarfile.open(archive) as tar:
        tar.extractall(RESOURCES, filter="data")  # contains one folder: python/
    home = RESOURCES / "python"
    return home / "python.exe" if IS_WINDOWS else home / "bin" / "python3"


def install_packages(python: Path) -> None:
    step("Installing the locked Python packages")
    requirements = ROOT / "build" / "requirements.txt"
    subprocess.run(
        ["uv", "export", "--quiet", "--frozen", "--no-dev", "--no-emit-project"]
        + ["--project", str(ROOT / "backend"), "--output-file", str(requirements)],
        check=True,
    )
    subprocess.run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
        + ["--no-deps", "--only-binary=:all:", "--require-hashes", "--no-compile"]
        + ["-r", str(requirements)],
        check=True,
        env={**os.environ, "PYTHONNOUSERSITE": "1"},
    )


def copy_backend() -> None:
    step("Copying the backend")
    shutil.copytree(
        ROOT / "backend" / "trendknip",
        RESOURCES / "backend" / "trendknip",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def install_ffmpeg(pins: dict[str, str], suffix: str) -> Path:
    folder = RESOURCES / "ffmpeg"
    folder.mkdir()
    for name in ("ffmpeg", "ffprobe"):
        key = name.upper()
        archive = fetch([pins[f"{key}_URL_{suffix}"]], pins[f"{key}_SHA256_{suffix}"])
        with zipfile.ZipFile(archive) as bundle:
            member = next(m for m in bundle.namelist() if m.rsplit("/", 1)[-1] == name + EXE)
            target = folder / (name + EXE)
            with bundle.open(member) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out)
        target.chmod(0o755)
    return folder


def check_ffmpeg(folder: Path) -> None:
    """Both filters must work, not just be listed: render a caption with x264."""
    step("Testing FFmpeg with libass and libx264")
    work = ROOT / "build" / "ffmpeg-check"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    (work / "check.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nTrendKnip\n")
    subprocess.run(
        [str(folder / f"ffmpeg{EXE}"), "-v", "error", "-f", "lavfi"]
        + ["-i", "color=black:s=320x240:d=0.5", "-vf", "subtitles=check.srt"]
        + ["-c:v", "libx264", "-y", "check.mp4"],
        check=True,
        cwd=work,
    )
    subprocess.run([str(folder / f"ffprobe{EXE}"), "-v", "error", "check.mp4"], check=True, cwd=work)
    # Builds with --enable-nonfree say so themselves and may not be passed on.
    license_text = subprocess.run(
        [str(folder / f"ffmpeg{EXE}"), "-v", "quiet", "-L"], capture_output=True, text=True
    ).stdout
    if "not legally redistributable" in license_text:
        if platform.system() != "Linux":
            raise SystemExit("This FFmpeg build may not be redistributed.")
        print("    Note: this Linux build is for testing only and may not be redistributed.")
    if platform.system() == "Darwin":
        linked = subprocess.run(
            ["otool", "-L", str(folder / "ffmpeg")], check=True, capture_output=True, text=True
        ).stdout
        if "/opt/homebrew" in linked or "/usr/local" in linked:
            raise SystemExit("This FFmpeg depends on Homebrew and would not run elsewhere.")


def copy_licenses(python: Path) -> None:
    folder = RESOURCES / "licenses"
    folder.mkdir()
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy(ROOT / name, folder)
    shutil.copytree(ROOT / "scripts" / "licenses", folder, dirs_exist_ok=True)
    listing = subprocess.run(
        # An option, because -I ignores PYTHONUTF8. Windows would use an old encoding.
        [str(python), "-I", "-X", "utf8", str(ROOT / "scripts" / "list_licenses.py")],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    (folder / "python-packages.txt").write_text(listing, encoding="utf-8")


def trim(python: Path) -> None:
    """Remove what the app never uses, to stay below the size goal."""
    step("Removing unused files")
    home = python.parent if IS_WINDOWS else python.parent.parent
    for pattern in ("**/__pycache__", "**/site-packages/*/tests", "**/idlelib", "**/turtledemo"):
        for path in list(home.glob(pattern)):
            shutil.rmtree(path, ignore_errors=True)
    for name in ("include", "share"):
        shutil.rmtree(home / name, ignore_errors=True)
    # Of Pokka the app uses the program, and the words and word kinds of English. Its voices
    # bring their own files. See _pokka in create/voices/engines.py.
    for path in home.glob("**/site-packages/pokka/frontend/**/*.json*"):
        if path.name != "en_us.json.gz":
            path.unlink()


def compile_python(python: Path, version: str) -> None:
    """Store the bytecode, because the app may not write it later (backend.rs).

    Without it, every start compiles all source again, which takes seconds. The
    source is not checked at the start, so an update has to replace all of it.
    """
    step("Compiling the Python source")
    tag = "cpython-" + "".join(version.split(".")[:2])
    compiled = {
        path: path.parent / "__pycache__" / f"{path.stem}.{tag}.pyc"
        for path in sorted(RESOURCES.rglob("*.py"))
    }
    fitting = [path for path, target in compiled.items() if fits(target)]
    subprocess.run(
        [str(python), "-m", "compileall", "-qq", "--invalidation-mode", "unchecked-hash"]
        + ["-s", str(RESOURCES), "-i", "-"],
        input="\n".join(map(str, fitting)),
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    # Packages may contain a file that is no valid Python, such as a broken test.
    missing = [path for path in fitting if not compiled[path].is_file()]
    print(f"    Path too long: {len(compiled) - len(fitting)}, not valid: {len(missing)}")
    if any(path.is_relative_to(RESOURCES / "backend") for path in missing):
        raise SystemExit("The backend was not compiled.")


def fits(path: Path) -> bool:
    return len(str(path.relative_to(RESOURCES))) <= MAX_PATH_LENGTH


def check_path_lengths() -> None:
    if long := [str(path) for path in RESOURCES.rglob("*") if not fits(path)]:
        raise SystemExit("These paths are too long for Windows:\n  " + "\n  ".join(long))


def check_backend(python: Path) -> None:
    step("Testing the bundled backend")
    code = (
        "import importlib, pkgutil, trendknip;"
        "[importlib.import_module(module.name)"
        " for module in pkgutil.walk_packages(trendknip.__path__, 'trendknip.')];"
        "from trendknip.pipeline.engines.faster_whisper import import_whisper;"
        "import_whisper();"
        # Optional parts of the import: a missing one would only show with a real video.
        "import subprocess, yt_dlp, yt_dlp_ejs;"
        "from trendknip.create.voices.engines import _pokka;"
        "program, words = _pokka();"
        "program.EnPosTagger.from_file(str(words / 'en_pos.bin.gz'));"
        "from deno import find_deno_bin;"
        "subprocess.run([find_deno_bin(), '--version'], check=True);"
        "print('OK', trendknip.__version__)"
    )
    subprocess.run(
        [str(python), "-c", code],
        check=True,
        cwd=RESOURCES / "backend",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"},
    )


def check_telemetry() -> None:
    step("Looking for usage trackers")
    if found := find_telemetry.find(RESOURCES):
        listing = "\n".join(f"  {path.relative_to(RESOURCES)}: {address}" for path, address in found)
        raise SystemExit(f"These libraries can report to their makers:\n{listing}")


def check_minimum_macos() -> None:
    """What runs on this build machine may not run on an older Mac."""
    if platform.system() != "Darwin":
        return
    step("Checking the minimum macOS version")
    config = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    promised = tuple(
        int(part) for part in config["bundle"]["macOS"]["minimumSystemVersion"].split(".")
    )
    too_new = [
        f"  {path.relative_to(RESOURCES)}: {needed[0]}.{needed[1]}"
        for kind in ("program", "library")
        for path in list_macho.find(RESOURCES, kind)
        if (needed := list_macho.minimum_macos(path)) and needed > promised
    ]
    if too_new:
        raise SystemExit("These files need a newer macOS than promised:\n" + "\n".join(too_new))


def main() -> None:
    key = (platform.system(), platform.machine())
    if key not in TARGETS:
        raise SystemExit(f"Unsupported build platform: {key}")
    suffix, triple = TARGETS[key]
    pins = read_pins()

    shutil.rmtree(RESOURCES, ignore_errors=True)
    RESOURCES.mkdir(parents=True)

    python = install_python(pins, suffix, triple)
    install_packages(python)
    copy_backend()
    check_ffmpeg(install_ffmpeg(pins, suffix))
    copy_licenses(python)
    check_backend(python)
    check_telemetry()
    check_minimum_macos()
    trim(python)
    compile_python(python, pins["PYTHON_VERSION"])
    check_path_lengths()

    size = sum(f.stat().st_size for f in RESOURCES.rglob("*") if f.is_file())
    step(f"Runtime ready: {size / 1e6:.0f} MB uncompressed")


if __name__ == "__main__":
    sys.exit(main())
