"""A copy that is cut off by closing the app, with real processes."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import httpx
import pytest
from backend_process import Backend

pytestmark = pytest.mark.slow

SIZE = 2 * 1024**3


@pytest.mark.parametrize("how", ["kill", "close"])
def test_leaves_no_file_and_no_project(tmp_path: Path, how: str) -> None:
    home = tmp_path / "home"
    video = tmp_path / "Lange opname.mp4"
    with video.open("wb") as file:
        file.truncate(SIZE)  # takes no room itself

    with Backend(home) as backend:

        def add() -> None:
            body = {"path": str(video), "import_id": "mine"}
            with pytest.raises(httpx.HTTPError):
                backend.api("POST", "/sources/import", json=body)

        copying = threading.Thread(target=add)
        copying.start()
        deadline = time.monotonic() + 20
        while not (backend.api("GET", "/sources/importing/mine")["progress"] or 0) > 0:
            assert time.monotonic() < deadline
        assert backend.api("GET", "/health")["work"] == ["import"]
        assert list((home / "media").glob("incoming-*/source.mp4"))
        getattr(backend, how)()
        copying.join(20)

    with Backend(home) as backend:
        assert backend.api("GET", "/sources") == []
        assert [path for path in (home / "media").rglob("*") if path.is_file()] == []
