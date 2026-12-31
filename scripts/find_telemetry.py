"""Look for addresses of known usage trackers in the native libraries in a folder.

    python scripts/find_telemetry.py FOLDER

Prints what it finds and fails, except where the app is known to switch the reports off
(backend/trendknip/privacy.py). ``prepare_runtime.py`` runs this on every installer, and
the tests of the backend run it on the development environment.

It cannot see addresses that a program puts together while it runs, nor trackers that are
not in the list. MediaPipe 0.10.35, for example, contains only "https://play.goo".
"""

from __future__ import annotations

import sys
from pathlib import Path

ADDRESSES = (
    b"events.data.microsoft.com",
    b"applicationinsights",
    b"dc.services.visualstudio.com",
    b"vortex.data.microsoft.com",
    b"play.goo",
    b"google-analytics.com",
    b"app-measurement.com",
    b"firebaselogging",
    b"telemetry.nvidia.com",
    b"ingest.sentry.io",
    b"api.segment.io",
    b"api.mixpanel.com",
    b"amplitude.com",
    b"bugsnag.com",
    b"i.posthog.com",
    b"scarf.sh",
)

#: Part of a path -> addresses that are there, but that nothing is sent to. ONNX Runtime
#: obeys ORT_DISABLE_TELEMETRY, which backend/tests/test_privacy.py checks.
SWITCHED_OFF = {"onnxruntime": {b"events.data.microsoft.com"}}

LIBRARIES = {".so", ".dylib", ".pyd", ".dll", ".exe"}


def is_native(path: Path) -> bool:
    return bool(LIBRARIES & set(path.suffixes)) and path.is_file() and not path.is_symlink()


def find(folder: Path) -> list[tuple[Path, str]]:
    """Every library with an address that is not known to be switched off."""
    found = []
    for path in sorted(folder.rglob("*")):
        if not is_native(path):
            continue
        content = path.read_bytes()
        inside = path.relative_to(folder).parts
        known = {a for name, addresses in SWITCHED_OFF.items() if name in inside for a in addresses}
        found += [
            (path, address.decode())
            for address in ADDRESSES
            if address in content and address not in known
        ]
    return found


def main() -> int:
    found = find(Path(sys.argv[1]))
    for path, address in found:
        print(f"{path}: {address}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
