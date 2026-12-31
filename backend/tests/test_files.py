"""Files and folders that another program holds for a moment, as on Windows."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from trendknip import files


def test_a_folder_that_is_in_use_for_a_moment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()
    (folder / "file").write_text("x")
    remove, refused = shutil.rmtree, []

    def held_twice(path: Path, **options: Any) -> None:
        if len(refused) < 2:
            refused.append(path)
        else:
            remove(path, **options)

    monkeypatch.setattr(files.shutil, "rmtree", held_twice)
    monkeypatch.setattr(files, "_REPLACE_WAIT_S", 0)

    files.remove_folder(folder)

    assert not folder.exists()
    assert len(refused) == 2
