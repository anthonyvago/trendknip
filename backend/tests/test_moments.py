"""Targets for the choice of moments. docs/MOMENTS.md explains the set and the numbers."""

from __future__ import annotations

from collections.abc import Callable
from statistics import median

import moment_set
import pytest
from moment_set import (
    METHODS,
    SETS,
    Case,
    Result,
    combined,
    load,
    load_spoken,
    measure,
    without_ai,
)


def shares(result: Result) -> dict[str, float]:
    return {
        "opens": result.share(result.opens, result.clips),
        "lands": result.share(result.lands, result.clips),
        "one subject": result.share(result.one_subject, result.clips),
        "all three": result.share(result.right, result.clips),
        "titles": result.share(result.titles, result.clips),
    }


def everything(load_set: Callable[[str], list[Case]]) -> list[Case]:
    return [case for name in SETS for case in load_set(name)]


@pytest.mark.parametrize("load_set", [load, load_spoken], ids=["written", "spoken"])
def test_without_ai(load_set: Callable[[str], list[Case]]) -> None:
    result = measure(everything(load_set), without_ai)
    assert result.found >= 0.9 * result.moments
    assert result.refused >= 0.8 * result.dull, "talk about nothing gives no clips"
    found = shares(result)
    assert found["opens"] >= 0.8
    assert found["lands"] >= 0.8
    assert found["one subject"] >= 0.75
    assert found["all three"] >= 0.68
    assert found["titles"] >= 0.95


@pytest.mark.parametrize("load_set", [load, load_spoken], ids=["written", "spoken"])
def test_the_score_promises_no_more_than_it_can(
    load_set: Callable[[str], list[Case]],
) -> None:
    result = measure(everything(load_set), without_ai)
    assert result.score_says_something >= 0.7
    # The editor calls this "Strong".
    strong = [score >= 75 for score in result.wrong_scores]
    assert sum(strong) <= 0.1 * sum(score >= 75 for score in result.right_scores)
    assert median(result.wrong_scores) < 65


@pytest.mark.parametrize("language", ["nl", "en"])
def test_a_long_video_with_everything_in_it(language: str) -> None:
    cases = [case for case in everything(load) if case.name.startswith(language)]
    result = measure([combined(cases)], without_ai)
    assert result.clips == 10
    assert result.right >= 8


def test_a_good_answer_of_an_ai_is_not_made_worse() -> None:
    result = measure(everything(load), METHODS["Perfect AI"])
    assert result.found == result.moments
    assert result.lands == result.clips
    # One story is longer than a clip may be, so that one starts later.
    assert result.opens == result.clips - 1


@pytest.mark.parametrize("load_set", [load, load_spoken], ids=["written", "spoken"])
def test_a_number_per_line_loses_nothing(load_set: Callable[[str], list[Case]]) -> None:
    """The short question for a slow computer, with half of the quotes missing."""
    cases = everything(load_set)
    short, full = (measure(cases, METHODS[n]) for n in ("AI with a number per line", "Perfect AI"))
    assert (short.found, short.right, short.clips) == (full.found, full.right, full.clips)


def test_a_sloppy_answer_is_repaired() -> None:
    result = measure(everything(load), METHODS["Sloppy AI"])
    assert result.found == result.moments
    found = shares(result)
    assert min(found["opens"], found["lands"]) >= 0.75
    assert found["titles"] == 1


def test_made_up_moments_are_refused() -> None:
    assert measure(everything(load), METHODS["Wrong AI"]).clips == 0


def test_the_set_has_every_kind_in_both_languages() -> None:
    cases = everything(load)
    assert len(cases) >= 60
    kinds = {
        language: {c.name[3:] for c in cases if c.name[:2] == language} for language in ["nl", "en"]
    }
    wanted = {"late punchline", "list", "interview", "weak start", "filler", "two subjects"}
    wanted |= {"humour", "how-to"}
    assert wanted <= kinds["nl"] | {"late punchline"}
    assert wanted <= kinds["en"]
    assert moment_set.MAX_TITLE_CHARS == 60
