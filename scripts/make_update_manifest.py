"""Write the ``latest.json`` that the Tauri updater of the app reads.

    python scripts/make_update_manifest.py --artifacts build/artifacts \
        --version 1.2.0 --base-url https://example.org/v1.2.0 --output latest.json

Expects the files of build_macos.sh and build_windows.sh together, each with its
``.sig``. See SPECIFICATION.md, chapter 11.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

#: Tauri's platform name -> file name of the update for it.
PLATFORMS = {
    "darwin-aarch64": "TrendKnip_{version}_aarch64.app.tar.gz",
    "windows-x86_64": "TrendKnip_{version}_x64-setup.exe",
}


def key_id(encoded: str, what: str) -> bytes:
    """Return the key number in a Tauri signature or public key.

    Both are base64 of a minisign file: a comment line, then base64 of two bytes
    for the algorithm, eight for the key number, and the key or signature itself.
    """
    try:
        lines = base64.b64decode(encoded, validate=True).decode("utf-8").splitlines()
        payload = base64.b64decode(lines[1], validate=True)
    except (binascii.Error, UnicodeDecodeError, IndexError) as error:
        raise SystemExit(f"{what} is not a valid Tauri key or signature: {error}") from error
    if len(payload) < 42:
        raise SystemExit(f"{what} is not a valid Tauri key or signature: too short")
    return payload[2:10]


def read_signature(artifact: Path, pubkey: str | None) -> str:
    if not artifact.is_file():
        raise SystemExit(f"Missing update file: {artifact}")
    path = artifact.with_name(artifact.name + ".sig")
    if not path.is_file():
        raise SystemExit(f"Missing signature: {path}\nWas TAURI_SIGNING_PRIVATE_KEY set?")
    signature = path.read_text(encoding="utf-8").strip()
    signed_by = key_id(signature, path.name)
    # Installed apps would refuse such an update, and nobody would notice until then.
    if pubkey and signed_by != key_id(pubkey.strip(), "The public key"):
        raise SystemExit(
            f"{path.name} was made with a different key than the public key in the app."
        )
    return signature


def build_manifest(
    artifacts: Path, version: str, notes: str, base_url: str, pubkey: str | None, now: datetime
) -> dict[str, object]:
    url = urlsplit(base_url)
    if url.scheme != "https" or not url.netloc:
        raise SystemExit(f"The base URL must start with https://, received {base_url!r}")
    platforms = {}
    for platform, template in PLATFORMS.items():
        name = template.format(version=version)
        platforms[platform] = {
            "signature": read_signature(artifacts / name, pubkey),
            "url": f"{base_url.rstrip('/')}/{quote(name)}",
        }
    return {
        "version": version,
        "notes": notes,
        "pub_date": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platforms": platforms,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create latest.json for the app updater.")
    parser.add_argument("--artifacts", type=Path, required=True, help="folder with all files")
    parser.add_argument("--version", required=True)
    parser.add_argument("--base-url", required=True, help="public address of that folder")
    parser.add_argument("--notes-file", type=Path, help="text shown in the app")
    parser.add_argument("--pubkey", help="public key of the app, to detect a wrong signing key")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    notes = args.notes_file.read_text(encoding="utf-8").strip() if args.notes_file else ""
    manifest = build_manifest(
        args.artifacts, args.version, notes, args.base_url, args.pubkey, datetime.now(UTC)
    )
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    args.output.write_text(text, encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
