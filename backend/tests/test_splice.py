"""Joining sound without clicks and without moving anything."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from trendknip.pipeline.splice import splice
from trendknip.pipeline.timeline import Cut, Timeline

RATE = 48_000


def run(tmp_path: Path, sound: np.ndarray, timeline: Timeline) -> np.ndarray:
    stereo = np.repeat(sound.astype(np.float32)[:, None], 2, axis=1)
    (tmp_path / "in").write_bytes(stereo.tobytes())
    splice(tmp_path / "in", tmp_path / "out", timeline, RATE)
    return np.fromfile(tmp_path / "out", dtype=np.float32).reshape(-1, 2)[:, 0]


def test_every_sample_lands_where_the_timeline_says(tmp_path: Path) -> None:
    timeline = Timeline(5.0, 9.0, [Cut(6.0, 6.7), Cut(7.12345, 8.54321)])
    seconds = np.arange(4 * RATE) / RATE + 5

    result = run(tmp_path, seconds, timeline)

    assert abs(len(result) - timeline.duration_s * RATE) <= 1
    joins = [timeline.to_clip(cut.start_s) for cut in timeline.cuts]
    for index in range(0, len(result), 97):
        if all(abs(index / RATE - join) > 0.0101 for join in joins):
            assert abs(timeline.to_source(index / RATE) - result[index]) < 1.6 / RATE


def test_no_click_at_a_join(tmp_path: Path) -> None:
    time = np.arange(2 * RATE) / RATE
    # The worst case: the wave stops at its top and goes on at its bottom.
    tone = np.sin(2 * np.pi * 100 * time)
    timeline = Timeline(0, 2, [Cut(0.5025, 1.0075)])

    result = run(tmp_path, tone, timeline)

    ordinary = np.abs(np.diff(tone)).max()
    assert np.abs(np.diff(result)).max() < 1.5 * ordinary


def test_sound_that_stops_early(tmp_path: Path) -> None:
    result = run(tmp_path, np.ones(RATE), Timeline(0, 3, [Cut(0.2, 0.5), Cut(1.5, 2.0)]))

    assert len(result) == round(0.7 * RATE)
