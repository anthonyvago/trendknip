"""What the locked packages need must match what the installer promises."""

from __future__ import annotations

import ast
import json
import re
import sys
import tomllib
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: Wheels that Python 3.12 on an Apple Silicon Mac can install.
WHEEL = re.compile(r"-(?:cp312|cp3\d+-abi3|py3|py2\.py3)-.*macosx_(\d+)_(\d+)_(?:arm64|universal2)")

#: Packages that an extra in pyproject.toml asks for on purpose.
EXTRAS = {"yt-dlp[default,deno]": ("yt-dlp-ejs", "deno")}


def test_the_minimum_macos_version_is_what_the_packages_need() -> None:
    lock = tomllib.loads((ROOT / "backend" / "uv.lock").read_text(encoding="utf-8"))
    needed = {
        (int(found[1]), int(found[2])): wheel["url"].rsplit("/", 1)[-1]
        for package in lock["package"]
        for wheel in package.get("wheels", [])
        if (found := WHEEL.search(wheel["url"]))
    }
    config = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    major, minor = config["bundle"]["macOS"]["minimumSystemVersion"].split(".")

    # Also when an older wheel of the same package exists: the build machine is newer, and
    # takes the newest wheel it can use.
    newest = max(needed)
    assert newest == (int(major), int(minor)), f"{needed[newest]} decides the minimum version"


def test_packages_that_were_left_out_on_purpose() -> None:
    lock = tomllib.loads((ROOT / "backend" / "uv.lock").read_text(encoding="utf-8"))
    names = {package["name"] for package in lock["package"]}
    # MediaPipe reports to Google without a way to turn that off. PyAV and OpenCV carry
    # their own FFmpeg, PyAV with parts under the GPL.
    assert not names & {"mediapipe", "av", "opencv-python", "opencv-contrib-python"}


def test_every_import_has_a_dependency_of_its_own() -> None:
    """Not a dev dependency, nor one that happens to come along with another package.

    Otherwise the tests pass here, and the installed app breaks.
    """
    project = tomllib.loads((ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8"))
    declared = {
        _normal(re.split(r"[^\w.-]", requirement, maxsplit=1)[0])
        for requirement in project["project"]["dependencies"]
    }
    declared |= {_normal(name) for extra in EXTRAS.values() for name in extra}
    assert all(extra in str(project["project"]["dependencies"]) for extra in EXTRAS)
    installed = packages_distributions()

    missing = {
        f"{path.relative_to(ROOT)}: {name}"
        for path in (ROOT / "backend" / "trendknip").rglob("*.py")
        for name in _imports(path)
        if name not in sys.stdlib_module_names | {"trendknip"}
        and not declared & {_normal(package) for package in installed.get(name, [])}
    }
    assert missing == set()


def _imports(path: Path) -> set[str]:
    """The packages that a file imports, also inside functions."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()
