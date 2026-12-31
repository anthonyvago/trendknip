"""The user's own footage behind videos from a prompt."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from helpers import make_client
from media_files import make_audio, make_video

from trendknip.create import footage
from trendknip.create.assemble import join, make_piece
from trendknip.create.model import Picture
from trendknip.create.pictures.base import Fetch, PictureError, Wish
from trendknip.create.pictures.own import OwnFootage
from trendknip.db import footage_store
from trendknip.importers.base import ImportFailed
from trendknip.pipeline import ffmpeg

WISH = Wish("a game", "stories", 2.0, "", video=0, scene=0, seed=5)


@pytest.fixture
def game(initialised_db: int, tmp_path: Path) -> Path:
    file = make_video(tmp_path / "my game.mp4", size="320x180", duration_s=30)
    footage.add(file)
    return file


def parts(count: int, used: list[Picture], seed: int = 5) -> list[Picture]:
    """What the next scenes get."""
    for scene in range(count):
        found = OwnFootage().find(replace(WISH, scene=scene, seed=seed), used)
        if found:
            used.append(found)
    return used


def overlapping(pictures: list[Picture], length: float = 2.6) -> list[float]:
    starts = sorted(picture.from_s for picture in pictures)
    return [b - a for a, b in zip(starts, starts[1:], strict=False) if b - a < length - 0.001]


def test_no_part_comes_back_in_one_creation(game: Path) -> None:
    used = parts(20, [])

    assert 6 <= len(used) <= 11, "30 seconds hold about ten parts"
    assert not overlapping(used)
    assert all(p.from_s + 2.6 <= 30 for p in used)


def test_the_next_video_prefers_new_parts(game: Path, tmp_path: Path) -> None:
    first = parts(3, [])
    for picture in first:
        OwnFootage().fetch(picture, WISH, Fetch(tmp_path, "scene"))

    second = parts(3, [], seed=6)

    assert not overlapping(first + second)


def test_the_file_is_not_copied(game: Path, trendknip_home: Path, tmp_path: Path) -> None:
    [picture] = parts(1, [])

    assert OwnFootage().fetch(picture, WISH, Fetch(tmp_path, "scene")) == game
    assert not list((trendknip_home / "footage").glob("*"))

    footage.remove(footage_store.list_all()[0].id)
    assert game.is_file(), "the file of the user has gone"
    assert OwnFootage().find(WISH, []) is None


def test_a_file_that_has_gone(game: Path, tmp_path: Path) -> None:
    [picture] = parts(1, [])
    game.unlink()

    assert OwnFootage().state().error_code == "footage_missing"
    assert OwnFootage().find(WISH, []) is None
    with pytest.raises(PictureError, match="not there") as error:
        OwnFootage().fetch(picture, WISH, Fetch(tmp_path, "scene"))
    assert error.value.code == "picture_missing"


def test_another_file_in_its_place(game: Path, tmp_path: Path) -> None:
    [picture] = parts(1, [])
    game.write_text("#EXTM3U\n#EXTINF:10,\nhttp://127.0.0.1:9/secret.ts\n")

    with pytest.raises(PictureError) as error:
        OwnFootage().fetch(picture, WISH, Fetch(tmp_path, "scene"))
    assert error.value.code == "picture_failed"


def test_a_scene_longer_than_the_footage(game: Path) -> None:
    assert OwnFootage().find(replace(WISH, duration_s=40), []) is None


@pytest.mark.parametrize("name", ["playlist.mp4", "talk.mp3", "short.mp4", "notes.txt", "gone.mp4"])
def test_what_is_refused(initialised_db: int, tmp_path: Path, name: str) -> None:
    file = tmp_path / name
    if name == "playlist.mp4":
        file.write_text("#EXTM3U\n#EXTINF:10,\nfile:///etc/passwd\n")
    elif name == "talk.mp3":
        make_audio(file)
    elif name == "short.mp4":
        make_video(file, size="320x180", duration_s=1)
    elif name == "notes.txt":
        file.write_text("hello")

    with pytest.raises(ImportFailed) as error:
        footage.add(file)

    expected = {
        "playlist.mp4": "unreadable_media",
        "talk.mp3": "no_picture",
        "short.mp4": "footage_too_short",
        "notes.txt": "unsupported_format",
        "gone.mp4": "file_missing",
    }
    assert error.value.code == expected[name]
    assert footage_store.list_all() == []


def test_the_routes(trendknip_home: Path, tmp_path: Path) -> None:
    file = make_video(tmp_path / "game.mp4", size="320x180", duration_s=4)
    with make_client() as client:
        added = client.post("/api/create/footage", json={"path": str(file)})
        again = client.post("/api/create/footage", json={"path": str(file)})
        sent = client.post(
            "/api/create/footage/upload", files={"file": ("../sent.mp4", file.read_bytes())}
        )
        listed = client.get("/api/create/footage").json()

        assert (added.status_code, sent.status_code) == (201, 201)
        assert added.json()["id"] == again.json()["id"]
        assert [item["filename"] for item in listed] == ["game.mp4", "../sent.mp4"]
        [kept] = (trendknip_home / "footage").iterdir()

        for item in listed:
            assert client.delete(f"/api/create/footage/{item['id']}").status_code == 204
        assert client.get("/api/create/footage").json() == []

        bad = client.post("/api/create/footage/upload", files={"file": ("x.mp4", b"no video")})
        assert (bad.status_code, bad.json()["detail"]["code"]) == (422, "unreadable_media")
        gone = client.post("/api/create/footage", json={"path": str(tmp_path / "no.mp4")})
        assert (gone.status_code, gone.json()["detail"]["code"]) == (404, "file_missing")

    assert file.is_file()
    assert not kept.exists()
    assert list((trendknip_home / "footage").iterdir()) == []


def test_the_part_becomes_a_piece_of_the_video(initialised_db: int, tmp_path: Path) -> None:
    """Lying gameplay with sound becomes an upright, silent piece of the asked part."""
    file = make_video(tmp_path / "game.mp4", size="640x360", fps="60", duration_s=12)
    footage.add(file)
    before = file.read_bytes()
    [picture] = parts(1, [])
    source = OwnFootage().fetch(picture, WISH, Fetch(tmp_path, "scene"))

    pieces = [
        make_piece(picture.model_copy(update={"file": str(source)}), 60, tmp_path, number=n)
        for n in range(2)
    ]
    video = join(pieces, tmp_path / "video.mp4")

    info = ffmpeg.probe(video)
    assert (info.width, info.height, info.fps, info.has_audio) == (1080, 1920, 30, False)
    assert info.duration_s == pytest.approx(4, abs=0.1)
    assert file.read_bytes() == before
