"""Offer a published release to the installed apps. Run by publish-update.yml.

    GH_REPO=owner/name python scripts/publish_update.py v1.2.0 [--prerelease]

The apps look at the file latest.json in the release `stable` or `beta`, depending on
the setting of the user. A normal release goes to both, a pre-release only to `beta`.
An app never goes back to a lower version, so a channel does not either.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_update_manifest import PLATFORMS, key_id
from set_version import parse

MANIFEST = "latest.json"
CHANNEL_NOTES = (
    "Installed copies of TrendKnip look here for updates. GitHub Actions keeps this up to date."
    " **Do not delete or change this release.** Download TrendKnip from the newest version instead."
)


def gh(*arguments: str) -> str:
    result = subprocess.run(["gh", *arguments], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise SystemExit(f"ERROR: gh {arguments[0]} {arguments[1]}: {result.stderr.strip()}")
    return result.stdout


def fetch(url: str) -> bytes | None:
    """Get a file the way the app does, without logging in. None if it is not there."""
    request = urllib.request.Request(url, headers={"User-Agent": "trendknip-release"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read(1_000_000)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise SystemExit(f"ERROR: {url} answers with {error.code}.") from error
    except OSError as error:
        raise SystemExit(f"ERROR: {url} cannot be reached: {error}") from error


def number(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def check_manifest(manifest: dict, version: str, base: str, pubkey: str) -> None:
    if manifest["version"] != version:
        raise SystemExit(f"ERROR: {MANIFEST} is for {manifest['version']}, not for {version}.")
    if set(manifest["platforms"]) != set(PLATFORMS):
        raise SystemExit(f"ERROR: {MANIFEST} is for {sorted(manifest['platforms'])} only.")
    for name, platform in manifest["platforms"].items():
        if key_id(platform["signature"], f"The signature for {name}") != key_id(
            pubkey, "TRENDKNIP_UPDATE_PUBKEY"
        ):
            raise SystemExit(f"ERROR: the update for {name} was signed with another key.")
        url = platform["url"]
        if not url.startswith(f"{base}/v{version}/"):
            raise SystemExit(f"ERROR: the update for {name} is at an unexpected address: {url}")
        if fetch(url) is None:
            raise SystemExit(f"ERROR: {url} does not exist. Were all files kept in the release?")


def offer(channel: str, version: str, manifest: Path, base: str) -> None:
    address = f"{base}/{channel}/{MANIFEST}"
    current = fetch(address)
    if current is not None and number(json.loads(current)["version"]) > number(version):
        print(f"::notice::The channel {channel} already has a newer version, so it stays as it is.")
        return
    channels = json.loads(gh("release", "list", "--limit", "1000", "--json", "tagName"))
    if channel not in {release["tagName"] for release in channels}:
        gh(
            *("release", "create", channel, "--title", f"Updates: {channel}"),
            *("--notes", CHANNEL_NOTES, "--latest=false"),
        )
    gh("release", "upload", channel, str(manifest), "--clobber")
    # GitHub can go on giving out the old file for a short while.
    for _ in range(30):
        found = fetch(address)
        if found is not None and json.loads(found)["version"] == version:
            print(f"::notice::Apps on the channel {channel} now get version {version}.")
            return
        time.sleep(10)
    raise SystemExit(f"ERROR: {address} does not offer version {version}.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Offer a release to the installed apps.")
    parser.add_argument("tag")
    parser.add_argument("--prerelease", action="store_true")
    options = parser.parse_args(argv)
    version = parse(options.tag)
    base = f"https://github.com/{os.environ['GH_REPO']}/releases/download"
    with tempfile.TemporaryDirectory() as folder:
        manifest = Path(folder, MANIFEST)
        gh("release", "download", options.tag, "--pattern", MANIFEST, "--dir", folder)
        content = json.loads(manifest.read_text(encoding="utf-8"))
        check_manifest(content, version, base, os.environ["TRENDKNIP_UPDATE_PUBKEY"].strip())
        for channel in ["beta"] if options.prerelease else ["beta", "stable"]:
            offer(channel, version, manifest, base)


if __name__ == "__main__":
    main()
