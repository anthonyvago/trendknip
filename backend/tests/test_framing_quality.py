"""How well automatic framing works on a fixed set of scenes. See docs/FRAMING.md."""

from __future__ import annotations

import pytest
from framing_scenes import MAX_ACCELERATION, SCENES, frame, score


@pytest.mark.parametrize("name", SCENES)
def test_scene(name: str) -> None:
    scene = SCENES[name]
    # Other noise in the measurements must not make a difference.
    for seed in range(5):
        result = score(scene, seed)
        assert result.inside >= scene.min_inside
        assert result.starts <= scene.max_starts
        assert result.acceleration <= MAX_ACCELERATION
        assert result.missed_cuts == 0
        assert 0 <= result.jumps <= scene.max_jumps
        assert result.whole <= scene.max_whole


@pytest.mark.parametrize("name", SCENES)
def test_segments_cover_the_clip_and_stay_in_the_frame(name: str) -> None:
    scene = SCENES[name]
    path = frame(scene)
    assert path.segments[0].start_s == 0
    assert path.segments[-1].end_s == scene.duration_s
    for before, after in zip(path.segments, path.segments[1:], strict=False):
        assert before.end_s == after.start_s
    for segment in path.segments:
        for keyframe in segment.keyframes:
            assert segment.start_s <= keyframe.t <= segment.end_s
            assert 0 <= keyframe.x <= scene.size[0] - segment.width
            assert 0 <= keyframe.y <= scene.size[1] - segment.height


def test_a_flash_does_not_nudge_the_picture() -> None:
    path = frame(SCENES["a flash, while someone sways"])
    assert len(path.segments) == 3
    assert len({keyframe.x for segment in path.segments for keyframe in segment.keyframes}) == 1
