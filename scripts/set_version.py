"""Keep the version number equal in every file that holds it.

python scripts/set_version.py                 print the version
python scripts/set_version.py 1.2.0           set it everywhere
python scripts/set_version.py --check         fail if the files disagree
python scripts/set_version.py --check v1.2.0  also compare with a release tag
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"\d+\.\d+\.\d+")

#: File -> patterns that must each match exactly once; the group is the version.
#: Text replacement rather than a parser, so the rest of the file stays as it is.
PLACES: dict[str, tuple[str, ...]] = {
    "src-tauri/tauri.conf.json": (r'^  "version": "([^"]+)"',),
    "src-tauri/Cargo.toml": (r'^\[package\]\nname = "trendknip"\nversion = "([^"]+)"',),
    "src-tauri/Cargo.lock": (r'^name = "trendknip"\nversion = "([^"]+)"',),
    "backend/pyproject.toml": (r'^\[project\]\nname = "trendknip"\nversion = "([^"]+)"',),
    "backend/uv.lock": (r'^name = "trendknip"\nversion = "([^"]+)"',),
    "backend/trendknip/__init__.py": (r'^__version__ = "([^"]+)"',),
    "frontend/package.json": (r'^  "version": "([^"]+)"',),
    "frontend/package-lock.json": (
        r'^  "version": "([^"]+)"',
        r'^    "": \{\n      "name": "trendknip-frontend",\n      "version": "([^"]+)"',
    ),
}


def _find(text: str, pattern: str, name: str) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    if len(matches) != 1:
        raise SystemExit(f"{name}: expected one version field, found {len(matches)}")
    return matches[0]


def read_versions(root: Path) -> dict[str, str]:
    found = {}
    for name, patterns in PLACES.items():
        text = (root / name).read_text(encoding="utf-8")
        for index, pattern in enumerate(patterns):
            label = name if index == 0 else f"{name} ({index + 1})"
            found[label] = _find(text, pattern, name).group(1)
    return found


def current_version(root: Path) -> str:
    versions = read_versions(root)
    if len(set(versions.values())) != 1:
        lines = "\n".join(f"  {version:<10} {name}" for name, version in versions.items())
        raise SystemExit(f"The version differs between files:\n{lines}")
    return next(iter(versions.values()))


def write_version(root: Path, version: str) -> None:
    # Compute everything first, so a missing field leaves no half-changed tree.
    changed = {}
    for name, patterns in PLACES.items():
        text = (root / name).read_text(encoding="utf-8")
        for pattern in patterns:
            start, end = _find(text, pattern, name).span(1)
            text = text[:start] + version + text[end:]
        changed[name] = text
    for name, text in changed.items():
        (root / name).write_text(text, encoding="utf-8", newline="\n")


def parse(value: str) -> str:
    version = value.removeprefix("v")
    if not VERSION.fullmatch(version):
        raise SystemExit(f"Not a version of the form X.Y.Z: {value!r}")
    return version


def main(argv: list[str] | None = None, root: Path = ROOT) -> None:
    parser = argparse.ArgumentParser(description="Set or check the version number.")
    parser.add_argument("version", nargs="?", help="X.Y.Z, a leading v is allowed")
    parser.add_argument("--check", action="store_true", help="only compare, change nothing")
    args = parser.parse_args(argv)
    wanted = parse(args.version) if args.version else None

    if wanted and not args.check:
        write_version(root, wanted)
    version = current_version(root)
    if wanted and wanted != version:
        raise SystemExit(f"The files say {version}, but {args.version} was expected.")
    print(version)


if __name__ == "__main__":
    main()
