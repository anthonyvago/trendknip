"""Crop path construction, smoothing, and tracking.

Jitter suppression, no interpolation across cuts, and correct crop geometry.
"""

from __future__ import annotations

import math
import re

import pytest

from trendknip.pipeline.reframe import croppath, smoothing
from trendknip.pipeline.reframe.croppath import (
    CropKeyframe,
    CropSegment,
    Strategy,
    centre_crop,
    target_crop_size,
)
from trendknip.pipeline.reframe.faces import FaceObservation
from trendknip.pipeline.reframe.tracker import build_tracks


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


class TestOneEuroFilter:
    def test_suppresses_stationary_jitter(self) -> None:
        # A still subject with +/-5px detection noise must not move the crop.
        samples = [(i * 0.2, 500 + (5 if i % 2 else -5)) for i in range(40)]

        smoothed = smoothing.smooth_series(samples, smoothing.SmoothingConfig())
        values = [v for _, v in smoothed[5:]]

        assert max(values) - min(values) < 3.0

    def test_follows_a_genuine_pan(self) -> None:
        # A real 400px move over 8s must actually be followed.
        samples = [(i * 0.2, 300 + i * 10) for i in range(40)]

        smoothed = smoothing.smooth_series(samples, smoothing.SmoothingConfig())

        assert smoothed[-1][1] > 600

    def test_dead_zone_holds_small_movements(self) -> None:
        config = smoothing.SmoothingConfig(dead_zone_px=20.0)
        samples = [(i * 0.2, 500 + i * 0.5) for i in range(10)]

        smoothed = smoothing.smooth_series(samples, config)

        assert smoothed[0][1] == pytest.approx(smoothed[-1][1], abs=1.0)

    def test_velocity_is_clamped(self) -> None:
        # A detection glitch must never whip the frame across the shot.
        config = smoothing.SmoothingConfig(max_velocity_px_s=100.0, dead_zone_px=1.0)
        samples = [(0.0, 0.0), (0.2, 0.0), (0.4, 5000.0), (0.6, 5000.0)]

        smoothed = smoothing.smooth_series(samples, config)

        for (t0, v0), (t1, v1) in zip(smoothed, smoothed[1:], strict=False):
            assert abs(v1 - v0) <= 100.0 * (t1 - t0) + 1e-6

    def test_single_sample_passes_through(self) -> None:
        assert smoothing.smooth_series([(0.0, 100.0)]) == [(0.0, 100.0)]

    def test_empty_input(self) -> None:
        assert smoothing.smooth_series([]) == []

    def test_filter_is_deterministic(self) -> None:
        samples = [(i * 0.2, 300 + math.sin(i) * 50) for i in range(30)]

        first = smoothing.smooth_series(samples)
        second = smoothing.smooth_series(samples)

        assert first == second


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

        assert croppath.position_expression(path, "x") == "657.00"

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

        assert tracks[0].mean_area > tracks[1].mean_area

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


def _evaluate(expression: str, t: float) -> float:
    """Evaluate an ffmpeg-style expression in Python, for test assertions only."""
    import re

    python_expression = re.sub(r"\blt\(", "_lt(", expression)
    python_expression = re.sub(r"\bif\(", "_if(", python_expression)
    return eval(  # noqa: S307 - test-only evaluation of expressions we generated
        python_expression,
        {
            "_if": lambda cond, a, b: a if cond else b,
            "_lt": lambda a, b: a < b,
            "t": t,
        },
    )
