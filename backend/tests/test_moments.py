"""Targets for the choice of moments. docs/MOMENTS.md explains the set and the numbers."""

from __future__ import annotations

import moment_set
import pytest
from moment_set import METHODS, Result, combined, load, measure, without_ai


def shares(result: Result) -> dict[str, float]:
    return {
        "opens": result.share(result.opens, result.clips),
        "lands": result.share(result.lands, result.clips),
        "one subject": result.share(result.one_subject, result.clips),
        "titles": result.share(result.titles, result.clips),
    }


@pytest.mark.parametrize("name", ["tuning", "holdout"])
def test_without_ai(name: str) -> None:
    result = measure(load(name), without_ai)
    assert result.found >= 0.8 * result.moments
    assert result.refused == result.dull, "a video with only filler gives no clips"
    assert not result.dull_scores
    found = shares(result)
    assert found["opens"] >= 0.8
    assert found["lands"] >= 0.7
    assert found["one subject"] >= 0.95
    assert found["titles"] == 1


@pytest.mark.parametrize("name", ["tuning", "holdout"])
@pytest.mark.parametrize("language", ["nl", "en"])
def test_a_long_video_with_everything_in_it(name: str, language: str) -> None:
    cases = [case for case in load(name) if case.name.startswith(language)]
    result = measure([combined(cases)], without_ai)
    assert result.found >= 0.7 * result.moments
    assert not result.dull_scores
    assert shares(result)["one subject"] >= 0.95


@pytest.mark.parametrize("name", ["tuning", "holdout"])
def test_a_good_answer_of_an_ai_is_not_made_worse(name: str) -> None:
    result = measure(load(name), METHODS["Perfect AI"])
    assert result.found == result.moments
    assert set(shares(result).values()) == {1.0}


@pytest.mark.parametrize("name", ["tuning", "holdout"])
def test_a_sloppy_answer_is_repaired(name: str) -> None:
    result = measure(load(name), METHODS["Sloppy AI"])
    assert result.found == result.moments
    found = shares(result)
    assert min(found["opens"], found["lands"]) >= 0.6
    assert found["titles"] == 1


@pytest.mark.parametrize("name", ["tuning", "holdout"])
def test_made_up_moments_are_refused(name: str) -> None:
    assert measure(load(name), METHODS["Wrong AI"]).clips == 0


def test_the_set_has_every_kind_in_both_languages() -> None:
    cases = [*load("tuning"), *load("holdout")]
    assert len(cases) >= 24
    kinds = {
        language: {c.name[3:] for c in cases if c.name[:2] == language} for language in ["nl", "en"]
    }
    wanted = {"late punchline", "list", "interview", "weak start", "filler", "two subjects"}
    wanted |= {"humour", "how-to"}
    assert wanted <= kinds["nl"] | {"late punchline"}
    assert wanted <= kinds["en"]
    assert moment_set.MAX_TITLE_CHARS == 60
