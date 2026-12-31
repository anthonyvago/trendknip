"""Where a sentence ends."""

from __future__ import annotations

import pytest

from trendknip.pipeline.transcript import Word


# The same examples as in frontend/src/features/editor/sentences.test.ts.
@pytest.mark.parametrize(
    "text", ["klaar.", "Really?", "stop!”", "dus…", "dr...", "No.", "I.", "etc."]
)
def test_ends_a_sentence(text: str) -> None:
    assert Word(text, 0, 1).ends_sentence


@pytest.mark.parametrize("text", ["Dr.", "(prof.", "J.", "d.w.z.", "bijv.", "woord", "en,"])
def test_does_not_end_a_sentence(text: str) -> None:
    assert not Word(text, 0, 1).ends_sentence


def test_an_abbreviation_is_no_clause_end_either() -> None:
    assert not Word("Dr.", 0, 1).ends_clause
    assert Word("en,", 0, 1).ends_clause
