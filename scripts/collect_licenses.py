"""Write the licence texts of the npm packages and Rust crates inside the app.

    python scripts/collect_licenses.py              both, into src-tauri/resources/licenses
    python scripts/collect_licenses.py rust --target x86_64-pc-windows-msvc

Lists only what is really shipped: the npm packages Vite put into the interface
(so build that first) and the crates linked into the program for one platform, both
in the versions of the lock files. Stops the build when a licence is not in ALLOWED
or a text is missing. The Python packages are done by prepare_runtime.py.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
MANIFEST = ROOT / "src-tauri" / "Cargo.toml"
OUTPUT = ROOT / "src-tauri" / "resources" / "licenses"
EXTRA_TEXTS = ROOT / "scripts" / "license_texts"

#: These allow a closed or open program that keeps the notices. MPL-2.0 also asks to
#: say where the source is, which the list does. Think before adding one.
ALLOWED = {
    "0BSD",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC0-1.0",
    "ISC",
    "MIT",
    "MIT-0",
    "MPL-2.0",
    "Unicode-3.0",
    "Unlicense",
    "Zlib",
}

#: These add small pieces of their own to the interface, which Vite does not list.
BUILD_TOOLS = ("rolldown", "tailwindcss", "vite")

#: Packages without the text, or without all of it: name prefix -> files in
#: scripts/license_texts, taken from the repository of the project.
MISSING_TEXTS = {
    "@tauri-apps/plugin-": ["tauri-plugins-MIT.txt"],
    "alloc-stdlib": ["rust-alloc-no-stdlib-BSD-3-Clause.txt"],
    "block2": ["objc2-MIT.txt"],
    "dispatch2": ["objc2-MIT.txt"],
    "dlopen2": ["dlopen2-MIT.txt"],
    "libappindicator-sys": ["libappindicator-rs-MIT.txt"],
    "objc2": ["objc2-MIT.txt"],
    # The second one is for the WebView2 loader of Microsoft in this crate.
    "webview2-com": ["webview2-rs-MIT.txt", "webview2-sdk-BSD-3-Clause.txt"],
}

LICENSE_FILE = re.compile(r"((un)?licen[sc]e|copying|copyright|notice)", re.IGNORECASE)
NOT_A_TEXT = {".js", ".rs", ".spdx", ".ts"}
RULE = "=" * 78


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    license: str
    source: str
    folder: Path

    def __str__(self) -> str:
        return f"{self.name} {self.version}"


def is_allowed(expression: str) -> bool:
    """Whether an SPDX expression can be met with licences from ALLOWED.

    Old crates write "MIT/Apache-2.0" for a choice.
    """
    tokens = re.findall(r"[()]|[^\s()]+", expression.replace("/", " OR "))
    position = 0

    def peek() -> str:
        return tokens[position] if position < len(tokens) else ""

    def take() -> str:
        nonlocal position
        position += 1
        return tokens[position - 1] if position <= len(tokens) else ""

    def one() -> bool:
        token = take()
        if token == "(":
            result = either()
            return take() == ")" and result
        if peek() == "WITH":
            token = f"{token} {take()} {take()}"
        return token in ALLOWED

    def both() -> bool:
        result = one()
        while peek() == "AND":
            take()
            result = one() and result
        return result

    def either() -> bool:
        result = both()
        while peek() == "OR":
            take()
            result = both() or result
        return result

    result = either()
    return result and position == len(tokens)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").strip()


def license_texts(package: Package) -> list[str]:
    # Subfolders too: some crates contain code of others with its own licence.
    files = [
        path
        for path in sorted(package.folder.rglob("*"))
        if LICENSE_FILE.match(path.name)
        and path.suffix.lower() not in NOT_A_TEXT
        and "node_modules" not in path.relative_to(package.folder).parts
        and path.is_file()
    ]
    for prefix, names in MISSING_TEXTS.items():
        if package.name.startswith(prefix):
            files += [EXTRA_TEXTS / name for name in names]
    return [read(path) for path in files]


def render(title: str, packages: Iterable[Package]) -> str:
    """The list, and every text once with the packages it belongs to."""
    packages = sorted(packages, key=lambda package: (package.name, package.version))
    problems = []
    texts: dict[str, tuple[str, list[str]]] = {}
    for package in packages:
        if not is_allowed(package.license):
            problems.append(f"{package}: licence {package.license or 'unknown'!r} is not allowed")
        found = license_texts(package)
        if not found:
            problems.append(f"{package}: no licence text, add it to scripts/license_texts")
        for text in found:
            users = texts.setdefault(" ".join(text.split()), (text, []))[1]
            if str(package) not in users:
                users.append(str(package))
    if problems:
        raise SystemExit("ERROR: check these licences:\n  " + "\n  ".join(problems))

    lines = [title, ""]
    for package in packages:
        lines += [str(package), f"    License: {package.license}", f"    Source: {package.source}"]
    for text, users in texts.values():
        lines += ["", RULE, "For: " + ", ".join(users), RULE, "", text]
    return "\n".join(lines) + "\n"


def npm_packages(frontend: Path = FRONTEND) -> list[Package]:
    report = frontend / "dist" / ".vite" / "licenses.json"
    if not report.is_file():
        raise SystemExit(f"ERROR: {report} is missing. Run npm run build first.")
    bundled = {(item["name"], item["version"]) for item in json.loads(read(report))}

    locked = json.loads(read(frontend / "package-lock.json"))["packages"]
    bundled |= {(name, locked[f"node_modules/{name}"]["version"]) for name in BUILD_TOOLS}
    packages = {}
    for path, item in locked.items():
        key = (path.rpartition("node_modules/")[2], item.get("version", ""))
        if key in bundled:
            packages[key] = Package(
                *key,
                item.get("license", ""),
                f"https://www.npmjs.com/package/{key[0]}/v/{key[1]}",
                frontend / path,
            )
    if missing := bundled - packages.keys():
        raise SystemExit(f"ERROR: not in package-lock.json: {sorted(missing)}. Run npm ci.")
    return list(packages.values())


def cargo(*arguments: str) -> str:
    return subprocess.run(
        ["cargo", *arguments, "--locked", "--manifest-path", str(MANIFEST)],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ).stdout


def rust_target() -> str:
    output = subprocess.run(["rustc", "-vV"], check=True, capture_output=True, text=True).stdout
    return next(line.split()[1] for line in output.splitlines() if line.startswith("host:"))


def rust_crates(target: str) -> list[Package]:
    # Only "tree" knows what ends up in the program. "metadata" also lists crates that
    # just the build needs, but it is the one that knows the folders.
    tree = cargo(
        *("tree", "--edges", "normal,no-proc-macro", "--target", target),
        *("--prefix", "none", "--no-dedupe", "--format", "{p}"),
    )
    linked = {tuple(line.split()[:2]) for line in tree.splitlines() if line}
    metadata = json.loads(cargo("metadata", "--format-version", "1", "--filter-platform", target))
    return [
        Package(
            crate["name"],
            crate["version"],
            crate["license"] or "",
            f"https://crates.io/crates/{crate['name']}/{crate['version']}",
            Path(crate["manifest_path"]).parent,
        )
        for crate in metadata["packages"]
        if (crate["name"], f"v{crate['version']}") in linked and crate["source"]
    ]


def copy_standard_library(output: Path) -> None:
    """The notices the Rust project makes for the library that is in every program."""
    sysroot = subprocess.run(
        ["rustc", "--print", "sysroot"], check=True, capture_output=True, text=True
    ).stdout.strip()
    notices = Path(sysroot, "share", "doc", "rust", "COPYRIGHT-library.html")
    if not notices.is_file():
        raise SystemExit(f"ERROR: {notices} is missing. Install Rust with rustup.")
    shutil.copy(notices, output / "rust-standard-library.html")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect the licence texts of npm and Rust.")
    parser.add_argument("part", nargs="?", choices=["npm", "rust"], help="default: both")
    parser.add_argument("--target", help="Rust platform, default: this one")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)

    def write(name: str, title: str, packages: list[Package]) -> None:
        (options.output / name).write_text(render(title, packages), encoding="utf-8")
        print(f"    {name}: {len(packages)} packages")

    if options.part != "rust":
        write("npm-packages.txt", "npm packages in the interface of TrendKnip", npm_packages())
    if options.part != "npm":
        target = options.target or rust_target()
        write("rust-crates.txt", f"Rust crates in TrendKnip ({target})", rust_crates(target))
        copy_standard_library(options.output)


if __name__ == "__main__":
    main()
