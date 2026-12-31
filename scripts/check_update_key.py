"""Check the keys for updates before a release is built, which takes an hour.

Reads TAURI_SIGNING_PRIVATE_KEY, TAURI_SIGNING_PRIVATE_KEY_PASSWORD, and
TRENDKNIP_UPDATE_PUBKEY, and signs a small file as a trial. Without a working pair, the
first version could never update itself.
"""

from __future__ import annotations

import base64
import binascii
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_update_manifest import read_signature

ROOT = Path(__file__).resolve().parents[1]
HELP = "See 'The key for updates' in docs/BUILDING.md."


def stop(message: str) -> SystemExit:
    # The first form shows on the summary page of the run in GitHub Actions.
    print(f"::error title=No release was built::{message} {HELP}")
    return SystemExit(f"ERROR: {message} {HELP}")


def sign(file: Path) -> None:
    pins = (ROOT / "scripts" / "pins.env").read_text(encoding="utf-8")
    version = pins.split("TAURI_CLI_VERSION=")[1].split()[0]
    subprocess.run(
        ["npx", "--yes", f"@tauri-apps/cli@{version}", "signer", "sign", str(file)],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
    )


def decode(text: str) -> bytes:
    try:
        return base64.b64decode(text, validate=True)
    except binascii.Error:
        return b""  # read_signature explains what is wrong


def check_keys(environment: dict[str, str], sign: Callable[[Path], None] = sign) -> None:
    public = environment.get("TRENDKNIP_UPDATE_PUBKEY", "").strip()
    if not environment.get("TAURI_SIGNING_PRIVATE_KEY", "").strip():
        raise stop("The secret TAURI_SIGNING_PRIVATE_KEY is missing.")
    if not public:
        raise stop("The variable TRENDKNIP_UPDATE_PUBKEY is missing.")
    if b"secret key" in decode(public):
        raise stop(
            "The variable TRENDKNIP_UPDATE_PUBKEY holds the private key. Others can have seen"
            " it, so delete the variable and make a new pair."
        )
    with tempfile.TemporaryDirectory() as folder:
        trial = Path(folder, "trial.txt")
        trial.write_text("TrendKnip", encoding="utf-8")
        try:
            sign(trial)
        except subprocess.CalledProcessError:
            raise stop(
                "Signing failed. TAURI_SIGNING_PRIVATE_KEY is not complete, or"
                " TAURI_SIGNING_PRIVATE_KEY_PASSWORD is not its password."
            ) from None
        try:
            read_signature(trial, public)
        except SystemExit as error:
            raise stop(f"The keys do not belong together: {error}") from None
    print("The keys for updates belong together and work.")


if __name__ == "__main__":
    check_keys(dict(os.environ))
