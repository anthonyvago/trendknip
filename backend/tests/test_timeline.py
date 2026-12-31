"""The one mapping between the time of the source and the time of the clip."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from trendknip.pipeline.timeline import Cut, Timeline

#: Also read by the interface, in ``features/editor/clipTime.test.ts``.
CASES = json.loads((Path(__file__).parent / "data" / "timeline.json").read_text())


@pytest.mark.parametrize("case", CASES)
def test_the_same_answers_as_the_interface(case: dict) -> None:
    cuts = [Cut(*cut) for cut in case["cuts"]]
    timeline = Timeline(case["start_s"], case["end_s"], cuts, case.get("intro_s", 0))

    assert timeline.duration_s == pytest.approx(case["duration_s"])
    for source, clip in case["to_clip"]:
        assert timeline.to_clip(source) == pytest.approx(clip)
    for clip, source in case["to_source"]:
        assert timeline.to_source(clip) == pytest.approx(source)


def random_timelines(seed: int) -> list[Timeline]:
    choose = random.Random(seed)
    found = []
    for _ in range(40):
        edges = sorted(choose.uniform(0, 90) for _ in range(2 + 2 * choose.randint(0, 12)))
        cuts = [Cut(a, b) for a, b in zip(edges[1:-1:2], edges[2:-1:2], strict=True)]
        found.append(Timeline(edges[0], edges[-1], cuts))
    return found


@pytest.mark.parametrize("seed", range(5))
def test_properties(seed: int) -> None:
    for timeline in random_timelines(seed):
        check(timeline)


def check(timeline: Timeline) -> None:
    removed = sum(cut.duration_s for cut in timeline.cuts)
    whole = timeline.end_s - timeline.start_s
    assert timeline.to_clip(timeline.start_s) == pytest.approx(0)
    assert timeline.duration_s == pytest.approx(whole - removed)

    moments = [timeline.start_s - 1 + i * (whole + 2) / 500 for i in range(501)]
    in_clip = [timeline.to_clip(moment) for moment in moments]
    # Never backwards, and never faster than the source.
    for (a, b), (x, y) in zip(
        zip(moments, moments[1:], strict=False),
        zip(in_clip, in_clip[1:], strict=False),
        strict=True,
    ):
        assert -1e-9 <= y - x <= b - a + 1e-9

    for moment, shown in zip(moments, in_clip, strict=True):
        cut = next((c for c in timeline.cuts if c.start_s <= moment < c.end_s), None)
        back = timeline.to_source(shown)
        if cut is None:
            assert back == pytest.approx(moment, abs=1e-6)
        else:
            assert shown == pytest.approx(timeline.to_clip(cut.start_s))
            # One of its edges; rounding decides which.
            assert min(abs(back - cut.start_s), abs(back - cut.end_s)) < 1e-6
        assert timeline.to_clip(back) == pytest.approx(shown, abs=1e-6)
        # What the clip shows is never in a cut.
        assert not any(c.start_s + 1e-6 < back < c.end_s - 1e-6 for c in timeline.cuts)
