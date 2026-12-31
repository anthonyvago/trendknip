"""Crop path construction, smoothing, and tracking.

Jitter suppression, no interpolation across cuts, and correct crop geometry.
"""

from __future__ import annotations

import math
import re

import numpy as np
import pytest

from trendknip.pipeline.reframe import camera, croppath
from trendknip.pipeline.reframe.croppath import (
    CropKeyframe,
    CropSegment,
    Strategy,
    centre_crop,
    target_crop_size,
)
from trendknip.pipeline.reframe.faces import FaceObservation
from trendknip.pipeline.reframe.scenes import Shot
from trendknip.pipeline.reframe.speaker import choose_subjects
from trendknip.pipeline.reframe.tracker import FaceTrack, build_tracks


def tracked(places: list[tuple[float, float]]) -> FaceTrack:
    """One person, seen at these times and horizontal positions."""
    faces = [
        FaceObservation(t=t, cx=cx, cy=400, width=200, height=260, eye_y=360, mar=0.05)
        for t, cx in places
    ]
    return FaceTrack(0, faces)


class TestTargetCropSize:
    def test_landscape_to_vertical(self) -> None:
        # 1080 * 9/16 = 607.5, rounded to the nearest even width.
        assert target_crop_size(1920, 1080, 9, 16) == (608, 1080)

    def test_square_output(self) -> None:
        assert target_crop_size(1920, 1080, 1, 1) == (1080, 1080)

    def test_landscape_source_to_landscape_output_is_full_frame(self) -> None:
        assert target_crop_size(1920, 1080, 16, 9) == (1920, 1080)

    def test_vertical_source_to_vertical_output_is_full_frame(self) -> None:
        assert target_crop_size(1080, 1920, 9, 16) == (1080, 1920)

    @pytest.mark.parametrize(
        ("sw", "sh"), [(1920, 1080), (1280, 720), (3840, 2160), (1440, 1080), (1920, 800)]
    )
    def test_dimensions_are_always_even(self, sw: int, sh: int) -> None:
        # Odd dimensions fail an h264 yuv420p encode outright.
        width, height = target_crop_size(sw, sh, 9, 16)

        assert width % 2 == 0
        assert height % 2 == 0

    def test_crop_never_exceeds_the_source(self) -> None:
        width, height = target_crop_size(1920, 1080, 9, 16)

        assert width <= 1920
        assert height <= 1080


class TestCentreCrop:
    def test_produces_one_static_segment(self) -> None:
        path = centre_crop(1920, 1080, 30.0)

        assert len(path.segments) == 1
        assert path.segments[0].is_static
        assert path.segments[0].strategy is Strategy.GENERAL

    def test_is_horizontally_centred(self) -> None:
        path = centre_crop(1920, 1080, 30.0)
        segment = path.segments[0]

        assert segment.keyframes[0].x == pytest.approx((1920 - segment.width) / 2)

    def test_spans_the_full_duration(self) -> None:
        path = centre_crop(1920, 1080, 42.5)

        assert path.segments[0].end_s == 42.5
        assert path.duration_s == 42.5


class TestCamera:
    """Crop of 600 in a frame of 1900, and a face of 200 wide."""

    def follow(self, *centres: float, extent: float = 600, room: float = 1300) -> np.ndarray:
        centre = np.array(centres)
        return camera.follow(
            centre - extent / 2, centre - 100, centre + 100, extent=extent, room=room
        )

    def test_stands_still_for_someone_who_sways(self) -> None:
        path = self.follow(*(900 + 50 * math.sin(i / 2) for i in range(60)))

        assert np.ptp(path) == 0
        assert path[0] == pytest.approx(600, abs=2)

    def test_leaves_before_the_face_reaches_the_edge(self) -> None:
        walk = [500] * 10 + [500 + 80 * i for i in range(11)] + [1300] * 10
        path = self.follow(*walk)

        assert path[0] < 260
        assert path[-1] > 940
        for start, centre in zip(path, walk, strict=True):
            assert start <= centre - 100
            assert centre + 100 <= start + 600

    def test_one_wrong_measurement_moves_nothing(self) -> None:
        track = tracked([(i / 5, 900 if i != 10 else 1700) for i in range(20)])
        left, right = track.edges(np.arange(20) / 5, "left", "right")

        path = camera.follow((left + right) / 2 - 300, left, right, extent=600, room=1300)

        assert np.ptp(path) == 0

    def test_a_face_larger_than_the_picture_is_centred(self) -> None:
        centre = np.full(10, 900.0)
        path = camera.follow(centre - 300, centre - 400, centre + 400, extent=600, room=1300)

        assert path == pytest.approx(np.full(10, 600))

    def test_never_leaves_the_frame(self) -> None:
        path = self.follow(*(50 + 90 * i for i in range(21)))

        assert path.min() >= 0
        assert path.max() <= 1300

    def test_moves_the_same_in_every_resolution(self) -> None:
        walk = np.array([500] * 5 + [500 + 60 * i for i in range(12)])

        small = self.follow(*walk)
        large = camera.follow(
            2 * walk - 600.0, 2 * walk - 200.0, 2 * walk + 200.0, extent=1200, room=2600
        )

        assert large == pytest.approx(2 * small, abs=1)


def crop_segment(
    start_s: float, end_s: float, *points: tuple[float, float, float], fit: bool = False
) -> CropSegment:
    return CropSegment(
        start_s=start_s,
        end_s=end_s,
        width=606,
        height=1080,
        keyframes=[CropKeyframe(*point) for point in points],
        fit=fit,
    )


def crop_path(*segments: CropSegment) -> croppath.CropPath:
    return croppath.CropPath(source_width=1920, source_height=1080, segments=list(segments))


def evaluate(expression: str, t: float) -> float:
    """Evaluate the small part of ffmpeg's language that these expressions use."""
    code = re.sub(r"\bif\(", "if_(", expression)
    names = {"if_": lambda c, a, b: a if c else b, "lt": lambda a, b: a < b, "t": t}
    return float(eval(code, {"__builtins__": {}}, names))


class TestExpressions:
    def test_a_still_shot_is_a_constant(self) -> None:
        path = crop_path(crop_segment(0, 5, (0, 657, 0)))

        assert croppath.position_expression(path, "x") == "657.0000"

    def test_follows_the_keyframes(self) -> None:
        path = crop_path(crop_segment(0, 4, (0, 100, 0), (2, 300, 0), (4, 200, 0)))
        expression = croppath.position_expression(path, "x")

        for t, x in ((0, 100), (1, 200), (2, 300), (3, 250), (4, 200)):
            assert evaluate(expression, t) == pytest.approx(x, abs=0.1)

    def test_holds_still_before_the_first_and_after_the_last_keyframe(self) -> None:
        path = crop_path(crop_segment(0, 9, (2, 100, 0), (4, 300, 0)))
        expression = croppath.position_expression(path, "x")

        assert evaluate(expression, 0.5) == 100
        assert evaluate(expression, 8) == 300

    def test_jumps_at_a_cut(self) -> None:
        path = crop_path(
            crop_segment(0, 2, (0, 0, 0), (2, 100, 0)), crop_segment(2, 4, (2, 900, 50))
        )

        x = croppath.position_expression(path, "x")
        assert evaluate(x, 2 - 1 / 30) == pytest.approx(98.3, abs=0.1)
        assert evaluate(x, 2) == 900
        assert evaluate(croppath.position_expression(path, "y"), 2) == 50

    def test_scales_with_the_picture(self) -> None:
        path = crop_path(crop_segment(0, 4, (0, 100, 0), (4, 300, 0)))

        assert evaluate(croppath.position_expression(path, "x", scale=2), 2) == 400

    def test_fit_is_on_only_during_its_shots(self) -> None:
        path = crop_path(
            crop_segment(0, 1, (0, 0, 0)),
            crop_segment(1, 2, (1, 0, 0), fit=True),
            crop_segment(2, 3, (2, 0, 0)),
        )

        assert [evaluate(croppath.fit_expression(path), t) for t in (0.5, 1, 1.9, 2)] == [
            0,
            1,
            1,
            0,
        ]

    def test_nesting_stays_shallow(self) -> None:
        # ffmpeg refuses an expression nested deeper than 100 levels.
        path = crop_path(*(crop_segment(i, i + 1, (i, i * 7 % 100, 0)) for i in range(1000)))

        expression = croppath.position_expression(path, "x")

        depth = deepest = 0
        for char in expression:
            depth += {"(": 1, ")": -1}.get(char, 0)
            deepest = max(deepest, depth)
        assert deepest < 30


class TestDecimation:
    def test_points_on_a_line_are_removed(self) -> None:
        frames = [CropKeyframe(float(t), t * 10.0, 0.0) for t in range(20)]

        assert croppath.decimate(frames) == [frames[0], frames[-1]]

    def test_direction_changes_are_kept(self) -> None:
        frames = [CropKeyframe(0, 0, 0), CropKeyframe(1, 100, 0), CropKeyframe(2, 0, 0)]

        assert croppath.decimate(frames) == frames

    def test_a_slow_curve_stays_within_a_pixel(self) -> None:
        # Each point is within a pixel of its neighbours, the curve as a whole is not.
        frames = [CropKeyframe(t / 5, 0.05 * t * t, 0.0) for t in range(100)]
        path = crop_path(
            crop_segment(0, 19.8, *((f.t, f.x, f.y) for f in croppath.decimate(frames)))
        )

        assert len(path.segments[0].keyframes) < 50
        expression = croppath.position_expression(path, "x")
        assert all(abs(evaluate(expression, f.t) - f.x) < 1.2 for f in frames)


class TestSerialisation:
    def test_crop_path_round_trips(self, tmp_path) -> None:
        original = croppath.CropPath(
            source_width=1920,
            source_height=1080,
            segments=[
                CropSegment(
                    start_s=0.0,
                    end_s=5.0,
                    width=606,
                    height=1080,
                    keyframes=[CropKeyframe(0.0, 100.0, 0.0), CropKeyframe(5.0, 200.0, 0.0)],
                    strategy=Strategy.TRACK,
                ),
                CropSegment(
                    start_s=5.0,
                    end_s=9.0,
                    width=1920,
                    height=1080,
                    keyframes=[CropKeyframe(5.0, 0.0, 0.0)],
                    strategy=Strategy.WIDE,
                    fit=True,
                ),
            ],
        )

        restored = croppath.CropPath.from_dict(original.to_dict())

        assert restored.source_width == 1920
        assert len(restored.segments) == 2
        assert restored.segments[0].strategy is Strategy.TRACK
        assert restored.segments[1].fit is True

    def test_saves_and_loads_from_disk(self, tmp_path) -> None:
        path = centre_crop(1920, 1080, 12.0)
        target = path.save(tmp_path / "crop.json")

        assert croppath.CropPath.load(target).duration_s == 12.0


class TestTracking:
    def _observation(self, t: float, cx: float, cy: float = 400.0) -> FaceObservation:
        return FaceObservation(t=t, cx=cx, cy=cy, width=200, height=260, eye_y=cy - 40, mar=0.05)

    def test_a_moving_face_becomes_one_track(self) -> None:
        observations = [self._observation(i * 0.2, 500 + i * 5) for i in range(20)]

        tracks = build_tracks(observations)

        assert len(tracks) == 1
        assert len(tracks[0].observations) == 20

    def test_two_separated_faces_become_two_tracks(self) -> None:
        observations = [
            obs
            for i in range(20)
            for obs in (self._observation(i * 0.2, 400), self._observation(i * 0.2, 1400))
        ]

        tracks = build_tracks(observations)

        assert len(tracks) == 2

    def test_a_long_gap_splits_a_track(self) -> None:
        early = [self._observation(i * 0.2, 500) for i in range(10)]
        late = [self._observation(20 + i * 0.2, 500) for i in range(10)]

        tracks = build_tracks(early + late)

        assert len(tracks) == 2

    def test_transient_detections_are_dropped(self) -> None:
        stable = [self._observation(i * 0.2, 500) for i in range(20)]
        blip = [self._observation(1.0, 1700)]

        tracks = build_tracks(stable + blip)

        assert len(tracks) == 1

    def test_tracks_rank_by_prominence(self) -> None:
        big = [
            FaceObservation(t=i * 0.2, cx=500, cy=400, width=400, height=500, eye_y=360, mar=0.1)
            for i in range(20)
        ]
        small = [
            FaceObservation(t=i * 0.2, cx=1500, cy=400, width=90, height=110, eye_y=380, mar=0.1)
            for i in range(20)
        ]

        tracks = build_tracks(big + small)

        assert [track.size for track in tracks] == [400, 90]

    def test_no_observations_gives_no_tracks(self) -> None:
        assert build_tracks([]) == []

    def test_mouth_activity_distinguishes_talking_from_still(self) -> None:
        talking = build_tracks(
            [
                FaceObservation(
                    t=i * 0.2,
                    cx=500,
                    cy=400,
                    width=200,
                    height=260,
                    eye_y=360,
                    mar=0.05 + (0.15 if i % 2 else 0.0),
                )
                for i in range(20)
            ]
        )[0]
        still = build_tracks(
            [
                FaceObservation(
                    t=i * 0.2, cx=1500, cy=400, width=200, height=260, eye_y=360, mar=0.05
                )
                for i in range(20)
            ]
        )[0]

        assert talking.mouth_activity(0.0, 4.0) > still.mouth_activity(0.0, 4.0)

    def test_a_face_that_is_lost_for_a_second_is_the_same_person(self) -> None:
        # They keep walking while the detector does not see them.
        observations = [
            self._observation(i * 0.2, 300 + 60 * i) for i in range(30) if not 10 <= i < 16
        ]

        (track,) = build_tracks(observations)

        assert track.is_visible(2.6)
        left, right = track.edges(np.array([2.6]), "left", "right")
        assert (left[0] + right[0]) / 2 == pytest.approx(300 + 60 * 13)


class TestWhomToShow:
    """Two people, a second apart in what they do. The larger scenes are elsewhere."""

    def person(self, index: int, cx: float, talks: tuple[float, float]) -> FaceTrack:
        return FaceTrack(
            index,
            [
                FaceObservation(
                    t=i / 5,
                    cx=cx,
                    cy=400,
                    width=200,
                    height=260,
                    eye_y=360,
                    mar=0.3 * (i % 2) if talks[0] <= i / 5 < talks[1] else 0.03,
                )
                for i in range(50)
            ],
        )

    def choose(self, *people: FaceTrack, speech=None) -> list[tuple[float, list[int]]]:
        subjects = choose_subjects(Shot(0, 10), people, room=(500, 900), speech=speech)
        assert subjects[0].start_s == 0
        assert subjects[-1].end_s == 10
        return [(s.start_s, [track.id for track in s.tracks]) for s in subjects]

    def test_shows_who_speaks_in_turn(self) -> None:
        (_, first), (change, second) = self.choose(
            self.person(0, 400, (0, 5)), self.person(1, 1500, (5, 10))
        )

        assert (first, second) == ([0], [1])
        assert change == pytest.approx(5, abs=0.6)

    def test_a_short_remark_changes_nothing(self) -> None:
        talker, other = self.person(0, 400, (0, 10)), self.person(1, 1500, (4, 5))

        assert self.choose(talker, other) == [(0, [0])]

    def test_shows_everyone_when_nobody_speaks(self) -> None:
        silent = (0, 0)

        assert self.choose(self.person(0, 400, silent), self.person(1, 1500, silent)) == [
            (0, [0, 1])
        ]

    def test_shows_everyone_who_fits_together(self) -> None:
        assert self.choose(self.person(0, 400, (0, 5)), self.person(1, 650, (5, 10))) == [
            (0, [0, 1])
        ]

    def test_a_mouth_that_moves_while_nothing_is_said_does_not_count(self) -> None:
        chewer, speaker = self.person(0, 400, (0, 5)), self.person(1, 1500, (5, 10))

        chosen = self.choose(chewer, speaker, speech=[(5, 10)])

        assert chosen[0][1] == [0, 1]
        assert chosen[-1][1] == [1]
