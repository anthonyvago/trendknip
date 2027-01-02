"""Finding faces with the real models, on drawings."""

from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path

import numpy as np
import pytest
from drawn_face import draw_face

from trendknip import models
from trendknip.pipeline.reframe import faces
from trendknip.pipeline.reframe import landmarker as landmarker_module
from trendknip.pipeline.reframe.faces import (
    FaceFinder,
    FaceObservation,
    _faces_in_squares,
    _to_observation,
)
from trendknip.pipeline.reframe.landmarker import FaceLandmarker
from trendknip.pipeline.reframe.tflite import UnsupportedModel, _Converter, to_onnx


@pytest.fixture(scope="module")
def model_file(cached_models: Path) -> Path:
    return cached_models / "face_landmarker" / "face_landmarker.task"


@pytest.fixture(scope="module")
def landmarker(model_file: Path) -> FaceLandmarker:
    return FaceLandmarker(model_file)


def look(landmarker: FaceLandmarker, image: np.ndarray, size: float = 1.0) -> list[FaceObservation]:
    found = [_to_observation(points) for points in _faces_in_squares(image, size, landmarker)]
    return sorted(found, key=lambda face: face.cx)


@pytest.mark.models
class TestRealModels:
    @pytest.mark.parametrize(
        ("name", "digest"),
        [
            ("face_detector", "db2f40d84acd6238c7022211ce2a97ad1f540e20baa482b499942c4157108d38"),
            (
                "face_landmarks_detector",
                "3db5b54bff83dc2c373c92733d87f417b16901c2ae7758606253a5bd30352018",
            ),
        ],
    )
    def test_conversion_is_the_one_that_was_checked(
        self, model_file: Path, name: str, digest: str
    ) -> None:
        """The results of exactly these files were compared with TensorFlow Lite's own.

        The largest difference was 0.0003 on a range of 250. After a change to the
        converter, compare again before changing the numbers here.
        """
        with zipfile.ZipFile(model_file) as bundle:
            converted = to_onnx(bundle.read(f"{name}.tflite"))
        assert hashlib.sha256(converted).hexdigest() == digest

    def test_place_and_size(self, landmarker: FaceLandmarker) -> None:
        (face,) = look(landmarker, draw_face())
        assert (face.cx, face.cy) == pytest.approx((270, 255), abs=5)
        assert face.width == pytest.approx(120, rel=0.12)
        assert face.eye_y == pytest.approx(231, abs=4)

    def test_mouth_follows_the_drawing(self, landmarker: FaceLandmarker) -> None:
        opening = [
            look(landmarker, draw_face(mouth=mouth))[0].mar for mouth in (0, 0.05, 0.1, 0.15, 0.2)
        ]
        assert opening[0] < 0.05
        assert opening == sorted(opening)
        assert opening[-1] > 0.4

    def test_every_face_in_a_wide_frame_is_found_once(self, landmarker: FaceLandmarker) -> None:
        left, right = draw_face(width=480, x=150), draw_face(width=480, x=330, mouth=0.15)
        first, second = look(landmarker, np.concatenate([left, right], axis=1))
        assert (first.cx, second.cx) == pytest.approx((150, 810), abs=5)
        assert second.mar > first.mar + 0.2

    def test_a_face_that_is_far_away_needs_smaller_squares(
        self, landmarker: FaceLandmarker
    ) -> None:
        image = draw_face(width=960, x=700, y=200, size=48)
        (face,) = look(landmarker, image, 0.6)
        assert (face.cx, face.width) == (pytest.approx(700, abs=4), pytest.approx(48, rel=0.15))

    def test_a_tilted_head(self, landmarker: FaceLandmarker) -> None:
        image = draw_face()
        ys, xs = np.mgrid[0:540, 0:540] - 270
        turn = np.radians(20)
        from_x = (xs * np.cos(turn) + ys * np.sin(turn) + 270).clip(0, 539).astype(int)
        from_y = (ys * np.cos(turn) - xs * np.sin(turn) + 270).clip(0, 539).astype(int)
        (face,) = look(landmarker, image[from_y, from_x])
        assert face.mar < 0.1

    def test_any_folder_name_works(self, model_file: Path, tmp_path: Path) -> None:
        # Libraries that open files themselves often fail on Windows for such a user name.
        folder = tmp_path / "José 日本"
        folder.mkdir()
        shutil.copy(model_file, folder)
        assert look(FaceLandmarker(folder / model_file.name), draw_face())

    def test_nobody(self, landmarker: FaceLandmarker) -> None:
        noise = np.random.default_rng(1).integers(0, 255, (540, 540, 3), dtype=np.uint8)
        assert look(landmarker, noise) == []
        assert look(landmarker, np.zeros((540, 540, 3), dtype=np.uint8)) == []

    def test_other_operations_are_refused(
        self, model_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with zipfile.ZipFile(model_file) as bundle:
            converter = _Converter(bundle.read("face_blendshapes.tflite"))
        with pytest.raises(UnsupportedModel):
            converter.convert()


def test_the_model_is_the_pinned_one() -> None:
    """The digests above belong to this file."""
    (file,) = models.FACE_LANDMARKER.files
    assert file.sha256.startswith("64184e229b26")


class TestCut:
    IMAGE = np.random.default_rng(0).integers(0, 255, (40, 60, 3), dtype=np.uint8)

    def cut(self, x: float, y: float, size: float, turns: float, pixels: int) -> np.ndarray:
        centre = np.array([x, y])
        return landmarker_module._cut(self.IMAGE, centre, size, turns * np.pi / 2, pixels) * 255

    def test_a_plain_part(self) -> None:
        assert self.cut(30, 20, 20, 0, 20) == pytest.approx(self.IMAGE[10:30, 20:40], abs=0.01)

    def test_a_quarter_turn(self) -> None:
        # Turning the camera to the right turns the picture to the left.
        expected = np.rot90(self.IMAGE[10:30, 20:40])
        assert self.cut(30, 20, 20, 1, 20) == pytest.approx(expected, abs=0.01)

    def test_outside_the_image_the_edge_continues(self) -> None:
        result = self.cut(0, 0, 20, 0, 20)
        assert result[0, 0] == pytest.approx(self.IMAGE[0, 0], abs=0.01)
        assert result[-1, 0] == pytest.approx(self.IMAGE[9, 0], abs=0.01)


@pytest.mark.models
class TestFollowing:
    """Somebody who was there a moment ago is not looked for everywhere again."""

    @pytest.fixture
    def finder(self, landmarker: FaceLandmarker, monkeypatch: pytest.MonkeyPatch) -> FaceFinder:
        monkeypatch.setattr(faces.models, "ensure", lambda *_, **__: None)
        monkeypatch.setattr(faces, "FaceLandmarker", lambda _: landmarker)
        return FaceFinder()

    @pytest.fixture
    def looks(self, monkeypatch: pytest.MonkeyPatch) -> list[float]:
        """Every time the whole image was searched."""
        found: list[float] = []

        def count(frame: np.ndarray, size: float, landmarker: FaceLandmarker) -> list[np.ndarray]:
            found.append(size)
            return _faces_in_squares(frame, size, landmarker)

        monkeypatch.setattr(faces, "_faces_in_squares", count)
        return found

    def test_somebody_who_walks(self, finder: FaceFinder, looks: list[float]) -> None:
        for step in range(11):
            x = 200 + 12 * step
            (face,) = finder.find(draw_face(x=x, mouth=0.02 * step), change=3)
            assert face.cx == pytest.approx(x, abs=6)
        assert len(looks) == 3, "once a second"

    def test_nobody_new_is_missed_for_long(self, finder: FaceFinder) -> None:
        alone = draw_face(width=960, x=250)
        together = np.where(np.arange(960)[None, :, None] < 480, alone, draw_face(width=960, x=700))
        seen = [len(finder.find(alone if i < 2 else together, change=3)) for i in range(8)]
        assert seen[-1] == 2

    def test_a_cut_and_somebody_who_leaves(self, finder: FaceFinder) -> None:
        finder.find(draw_face(x=150))
        (face,) = finder.find(draw_face(x=400), change=40)
        assert face.cx == pytest.approx(400, abs=6)
        assert finder.find(np.full((540, 540, 3), 90, dtype=np.uint8), change=20) == []

    def test_the_same_picture_costs_nothing(self, finder: FaceFinder, looks: list[float]) -> None:
        image = draw_face()
        first = finder.find(image)
        assert [finder.find(image, change=0.0) for _ in range(20)] == [first] * 20
        assert len(looks) == 1
