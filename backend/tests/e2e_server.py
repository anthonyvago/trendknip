"""Backend for the interface tests (frontend/e2e).

Starts from an empty data directory and replaces the outside world, so the tests
need no keys and no network. Each part of the app registers its own fakes in
``FAKES``: functions that patch modules before the server starts.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import e2e_customise
import e2e_generate
import e2e_import
import e2e_projects
import e2e_seed_publish
import e2e_settings
import e2e_world
import fake_youtube

from trendknip import config, server
from trendknip.create.voices import fetching

FAKES: list[Callable[[], None]] = [
    e2e_world.install,
    e2e_settings.install,
    fake_youtube.install,
    e2e_projects.install,
    e2e_import.install,
    e2e_seed_publish.install,
    e2e_customise.install,
    e2e_generate.install,
]


class MemoryKeyring:
    def __init__(self) -> None:
        self._values: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, name: str) -> str | None:
        return self._values.get((service, name))

    def set_password(self, service: str, name: str, value: str) -> None:
        self._values[(service, name)] = value

    def delete_password(self, service: str, name: str) -> None:
        self._values.pop((service, name), None)


def main() -> None:
    home = Path(os.environ["TRENDKNIP_HOME"])
    if "trendknip-e2e" not in home.name:
        raise SystemExit("Refusing to empty a directory that is not for these tests.")
    shutil.rmtree(home, ignore_errors=True)

    keyring = MemoryKeyring()
    config._keyring = lambda: keyring
    for fake in FAKES:
        fake()

    os.environ[fetching.ENV_OFF] = "1"
    sys.argv = ["trendknip.server", "--dev"]
    server.main()


if __name__ == "__main__":
    main()
