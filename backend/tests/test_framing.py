"""Which part of the picture a clip shows. Faces are made up, the video is real."""

from __future__ import annotations

import errno
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
import pytest
from media_files import make_video, run_ffmpeg

from trendknip.db.models import Clip, Framing, Source
from trendknip.pipeline import ffmpeg, framing
from trendknip.pipeline.framing import crop_path_for
from trendknip.pipeline.framing_turns import Urgency, turns
from trendknip.pipeline.reframe import (
    FaceDetectionUnavailable,
    croppath,
    faces,
    landmarker,
    looking,
)
from trendknip.pipeline.reframe import faces as faces_module
from trendknip.pipeline.reframe.faces import FaceObservation
from trendknip.pipeline.reframe.landmarker import Face
from trendknip.pipeline.reframe.looking import Seen, look
from trendknip.pipeline.reframe.scenes import Shot, split_at_cuts
from trendknip.pipeline.safe_area import above_face


@dataclass
class Workspace:
    root: Path


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path / "work")


@pytest.fixture
def clip() -> Clip:
    return Clip(id="clip", job_id="job", start_s=1.0, end_s=5.0)


@pytest.fixture
def source() -> Source:
    return Source(id="source", type="upload", path="/nowhere.mp4", width=1920, height=1080)


def face(t: float, cx: float, cy: float = 400, size: float = 200) -> FaceObservation:
    return FaceObservation(t=t, cx=cx, cy=cy, width=size, height=size, eye_y=cy - 30, mar=0.1)


class Detector:
    """Stands in for the detector: a face that walks from left to right."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, video: Path, *, start_s: float, end_s: float, width: int, **_: object):
        self.calls += 1
        steps = int((end_s - start_s) * 5)
        faces = [face(i / 5, width * (0.3 + 0.4 * i / steps)) for i in range(steps)]
        return Seen([Shot(0, end_s - start_s)], faces)


@pytest.fixture
def detector(monkeypatch: pytest.MonkeyPatch) -> Detector:
    fake = Detector()
    monkeypatch.setattr("trendknip.pipeline.reframe.look", fake)
    return fake


def only(path: croppath.CropPath) -> croppath.CropSegment:
    assert len(path.segments) == 1
    return path.segments[0]


class TestFixedModes:
    def test_center(self, clip: Clip, source: Source, workspace: Workspace) -> None:
        path = crop_path_for(
            clip, source, None, ratio="9:16", framing=Framing("center"), workspace=workspace
        )

        segment = only(path)
        assert (segment.width, segment.height) == (608, 1080)
        assert segment.keyframes[0].x == (1920 - 608) / 2
        assert (segment.start_s, segment.end_s) == (0, 4)

    @pytest.mark.parametrize(("x", "left"), [(0, 0), (0.25, 328), (1, 1312)])
    def test_manual(
        self, clip: Clip, source: Source, workspace: Workspace, x: float, left: float
    ) -> None:
        path = crop_path_for(
            clip,
            source,
            None,
            ratio="9:16",
            framing=Framing("manual", x=x, y=0.5),
            workspace=workspace,
        )

        assert only(path).keyframes[0].x == left

    def test_manual_moves_vertically_in_a_portrait_video(
        self, clip: Clip, source: Source, workspace: Workspace
    ) -> None:
        portrait = replace(source, width=1080, height=1920)

        path = crop_path_for(
            clip,
            portrait,
            None,
            ratio="1:1",
            framing=Framing("manual", x=0.5, y=1),
            workspace=workspace,
        )

        assert only(path).keyframes[0].y == 1920 - 1080

    def test_fit(self, clip: Clip, source: Source, workspace: Workspace) -> None:
        path = crop_path_for(
            clip, source, None, ratio="9:16", framing=Framing("fit"), workspace=workspace
        )

        assert only(path).fit

    @pytest.mark.parametrize("mode", ["auto", "center", "manual", "fit"])
    def test_sound_without_a_picture_has_no_segments(
        self, clip: Clip, source: Source, workspace: Workspace, mode
    ) -> None:
        podcast = replace(source, has_video=False, width=None, height=None)

        path = crop_path_for(
            clip, podcast, None, ratio="9:16", framing=Framing(mode), workspace=workspace
        )

        assert path.segments == []


class TestAuto:
    def path(self, clip: Clip, source: Source, workspace: Workspace, ratio: str = "9:16"):
        return crop_path_for(
            clip, source, None, ratio=ratio, framing=Framing(), workspace=workspace
        )

    def test_follows_the_face(
        self, clip: Clip, source: Source, workspace: Workspace, detector: Detector
    ) -> None:
        segment = only(self.path(clip, source, workspace))

        assert segment.strategy is croppath.Strategy.TRACK
        assert segment.keyframes[-1].x > segment.keyframes[0].x + 200

    def test_is_computed_once_per_range_and_ratio(
        self, clip: Clip, source: Source, workspace: Workspace, detector: Detector
    ) -> None:
        first = self.path(clip, source, workspace)
        assert self.path(clip, source, workspace) == first
        assert detector.calls == 1

        trimmed = self.path(replace(clip, end_s=3.0), source, workspace)
        assert trimmed.duration_s == 2
        assert detector.calls == 2

        square = self.path(clip, source, workspace, "1:1")
        assert (square.segments[0].width, square.segments[0].height) == (1080, 1080)
        assert detector.calls == 3

        # Undoing a trim finds the earlier result.
        assert self.path(clip, source, workspace) == first
        assert detector.calls == 3

    def test_a_video_of_the_right_shape_needs_no_faces(
        self, clip: Clip, source: Source, workspace: Workspace, detector: Detector
    ) -> None:
        portrait = replace(source, width=1080, height=1920)

        segment = only(self.path(clip, portrait, workspace))

        assert (segment.width, segment.height) == (1080, 1920)
        assert detector.calls == 0

    def test_without_the_face_model_the_centre_is_used_but_not_remembered(
        self,
        clip: Clip,
        source: Source,
        workspace: Workspace,
        detector: Detector,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def unavailable(*_: object, **__: object):
            raise FaceDetectionUnavailable("no model")

        with monkeypatch.context() as patch:
            patch.setattr("trendknip.pipeline.reframe.look", unavailable)
            path = self.path(clip, source, workspace)
        assert only(path).keyframes[0].x == (1920 - 608) / 2
        assert path.warning == framing.FACES_UNAVAILABLE
        # An export of it is a centred one, so it counts as outdated later.
        assert framing.framing_used(Framing(), path) == Framing("center")

        path = self.path(clip, source, workspace)
        assert only(path).strategy is croppath.Strategy.TRACK
        assert path.warning is None
        assert framing.framing_used(Framing(), path) == Framing()

    def test_a_damaged_cache_is_ignored(
        self, clip: Clip, source: Source, workspace: Workspace, detector: Detector
    ) -> None:
        self.path(clip, source, workspace)
        for file in (workspace.root / "crops").iterdir():
            file.write_text("{")

        assert only(self.path(clip, source, workspace)).strategy is croppath.Strategy.TRACK

    def test_a_full_disk_only_costs_the_cache(
        self,
        clip: Clip,
        source: Source,
        workspace: Workspace,
        detector: Detector,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def full(*_: object) -> None:
            raise OSError(errno.ENOSPC, "No space left on device")

        monkeypatch.setattr(croppath.CropPath, "save", full)

        assert only(self.path(clip, source, workspace)).strategy is croppath.Strategy.TRACK

    def test_cancelling_does_not_wait_for_another_clip(
        self, clip: Clip, source: Source, workspace: Workspace, detector: Detector
    ) -> None:
        other = turns.take("another clip", Urgency.OPEN, lambda: False)
        with other, pytest.raises(ffmpeg.Cancelled):
            crop_path_for(
                clip,
                source,
                None,
                ratio="9:16",
                framing=Framing(),
                workspace=workspace,
                cancelled=lambda: True,
            )
        # The turn is free again, so the next one just works.
        assert only(self.path(clip, source, workspace)).strategy is croppath.Strategy.TRACK

    def test_a_failed_model_download_is_not_an_error(
        self, monkeypatch: pytest.MonkeyPatch, clip: Clip, source: Source, workspace: Workspace
    ) -> None:
        def offline(*_: object, **__: object) -> Path:
            raise faces_module.models.ModelDownloadError("offline")

        monkeypatch.setattr(faces_module.models, "ensure", offline)

        assert only(self.path(clip, source, workspace)).keyframes[0].x == (1920 - 608) / 2

    def test_a_clip_of_an_older_version_keeps_its_frame_until_asked(
        self,
        clip: Clip,
        source: Source,
        workspace: Workspace,
        detector: Detector,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(framing, "AUTO_VERSION", 2)
            old = self.path(clip, source, workspace)
        assert self.path(clip, source, workspace) == old
        assert detector.calls == 1

        # Another part of the video never had one, and gets the new kind.
        self.path(replace(clip, end_s=4.0), source, workspace)
        assert detector.calls == 2

        framing.frame_again(clip, workspace)
        self.path(clip, source, workspace)
        assert detector.calls == 3

    def test_captions_keep_free_of_a_small_whole_picture(
        self, clip: Clip, source: Source, workspace: Workspace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        faces = [f for i in range(20) for f in (face(i / 5, 200), face(i / 5, 1700))]
        monkeypatch.setattr(
            "trendknip.pipeline.reframe.look", lambda *_, **__: Seen([Shot(0, 4)], faces)
        )
        # 1080 pixels wide, so 608 of the 1920 high.
        picture = self.path(clip, source, workspace).faces
        assert picture == pytest.approx((0.342, 0.658), abs=0.001)
        assert picture is not None
        assert 0.64 - above_face(0.55, 0.64, picture) <= picture[0]

    def test_faces_too_far_apart_show_the_whole_picture(
        self, clip: Clip, source: Source, workspace: Workspace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        faces = [f for i in range(20) for f in (face(i / 5, 200), face(i / 5, 1700))]
        monkeypatch.setattr(
            "trendknip.pipeline.reframe.look", lambda *_, **__: Seen([Shot(0, 4)], faces)
        )

        assert only(self.path(clip, source, workspace)).fit


@pytest.mark.parametrize(
    ("cuts", "starts"),
    [
        ([], [0]),
        ([2, 5], [0, 2, 5]),
        # Every cut counts, however close to another one or to the edge of the clip.
        ([0.3, 2, 2.03, 9.7], [0, 0.3, 2, 2.03, 9.7]),
        # But the start of the clip is not a cut, nor is the same one twice.
        ([0, 2, 2.001], [0, 2]),
    ],
)
def test_every_cut_starts_a_shot(cuts: list[float], starts: list[float]) -> None:
    shots = split_at_cuts(cuts, 10)

    assert [shot.start_s for shot in shots] == starts
    assert shots[-1].end_s == 10


class NoFaces:
    """Stands in for the part that finds faces, which needs a model."""

    def __init__(self, *_: object) -> None: ...

    def find(self, *_: object, **__: object) -> list[FaceObservation]:
        return []


def detect_shots(video: Path, **how: Any) -> list[Shot]:
    with mock.patch.object(looking, "FaceFinder", NoFaces):
        return look(video, width=640, height=360, **how).shots


@pytest.mark.slow
class TestShots:
    @pytest.fixture(scope="class")
    def cuts(self, tmp_path_factory: pytest.TempPathFactory) -> Path:
        """Three plain-looking shots that change at 2.0 and 3.5 seconds."""
        path = tmp_path_factory.mktemp("media") / "cuts.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2"),
            *("-f", "lavfi", "-i", "smptebars=s=640x360:r=30:d=1.5"),
            *("-f", "lavfi", "-i", "color=white:s=640x360:r=30:d=2"),
            "-filter_complex",
            "[0]setsar=1[a];[1]setsar=1[b];[2]setsar=1[c];[a][b][c]concat=n=3,format=yuv420p",
            str(path),
        )
        return path

    def test_cuts_are_found_at_the_exact_frame(self, cuts: Path) -> None:
        # 0.51 is between two frames, where rounding would show up first.
        for start_s in (0.0, 0.51):
            shots = detect_shots(cuts, start_s=start_s, end_s=5.0)

            assert [round(s.start_s + start_s, 3) for s in shots] == [start_s, 2.0, 3.5]
            assert shots[-1].end_s == pytest.approx(5.0 - start_s)

    def test_one_shot_without_cuts(self, tmp_path: Path) -> None:
        video = make_video(tmp_path / "one.mp4", size="320x180", duration_s=2)

        assert len(detect_shots(video, start_s=0, end_s=2)) == 1

    def test_colours_of_the_same_brightness(self, tmp_path: Path) -> None:
        video = tmp_path / "colours.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "color=0x305030:s=320x180:r=30:d=2,setsar=1"),
            *("-f", "lavfi", "-i", "color=0x803030:s=320x180:r=30:d=2,setsar=1"),
            *("-filter_complex", "[0][1]concat=n=2,format=yuv420p", str(video)),
        )

        assert [s.start_s for s in detect_shots(video, start_s=0, end_s=4)] == [0, 2]

    def test_can_be_cancelled(self, cuts: Path) -> None:
        with pytest.raises(ffmpeg.Cancelled):
            detect_shots(cuts, start_s=0, end_s=5, cancelled=lambda: True)


class TestSquares:
    """The detector sees squares; the result is in pixels of the whole frame."""

    def look(self, size: float, *faces: tuple[int, int]) -> list[FaceObservation]:
        """Faces of 40 pixels, drawn as grey blocks that the fake landmarker finds."""
        frame = np.zeros((540, 960, 3), dtype=np.uint8)
        for index, (x, y) in enumerate(faces, start=1):
            frame[y - 20 : y + 20, x - 20 : x + 20] = index

        class Landmarker:
            def find(self, square: np.ndarray) -> list[Face]:
                assert square.shape[0] == square.shape[1]
                found = []
                for index in range(1, len(faces) + 1):
                    ys, xs = np.nonzero(square[..., 0] == index)
                    if xs.size:
                        box = np.array([xs.min(), ys.min(), xs.max() + 1, ys.max() + 1])
                        found.append(Face(box.astype(float), np.zeros((2, 2))))
                return found

            def landmarks(self, image: np.ndarray, face: Face) -> np.ndarray:
                assert image is frame
                return np.tile(face.box.reshape(2, 2), (239, 1))

        found = faces_module._faces_in_squares(frame, size, Landmarker())
        return [faces_module._to_observation(points) for points in found]

    @pytest.mark.parametrize("size", faces_module.SQUARES)
    def test_every_face_is_found_once(self, size: float) -> None:
        places = [(30, 30), (400, 300), (480, 300), (930, 500)]

        found = self.look(size, *places)

        assert sorted((round(f.cx), round(f.cy)) for f in found) == sorted(places)
        assert all((f.width, f.height) == pytest.approx((40, 40)) for f in found)

    def test_nothing_there(self) -> None:
        assert self.look(1.0) == []

    def test_an_audience_does_not_take_forever(self) -> None:
        places = [(30 + 90 * i, 60 + 100 * j) for i in range(10) for j in range(4)]

        assert len(self.look(0.6, *places)) == faces_module.MAX_FACES


def test_every_ratio_has_an_even_size() -> None:
    assert all(w % 2 == 0 and h % 2 == 0 for w, h in framing.RATIOS.values())


def test_a_missing_system_library_means_no_face_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> None:
        raise ImportError("DLL load failed while importing onnxruntime")

    monkeypatch.setattr(faces.models, "ensure", lambda *_, **__: tmp_path / "model.task")
    monkeypatch.setattr(landmarker, "load_onnxruntime", fail)
    with pytest.raises(FaceDetectionUnavailable):
        look(tmp_path / "video.mp4", start_s=0, end_s=1, width=640, height=360)
