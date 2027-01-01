"""The list of voices: sorting, searching, and a source that is not there."""

from __future__ import annotations

import pytest

from trendknip.create.voices import registry
from trendknip.create.voices.base import SourceState, Voice, Wanted

STYLES = ("deep", "warm", "calm", "lively", "clear", "soft", "firm", "bright")


class Natural:
    """What a source of voices on this computer looks like that is not built yet."""

    id = "natural"

    def voices(self) -> list[Voice]:
        return [
            Voice(f"natural:{n}", f"Voice {n}", "en", "fm"[n % 2], styles=(STYLES[n % 8],))  # type: ignore[arg-type]
            for n in range(30)
        ]


class System:
    id = "system"

    def voices(self) -> list[Voice]:
        return [Voice("system:David", "David", "en", "m"), Voice("system:Xander", "X", "nl", "m")]


@pytest.fixture(autouse=True)
def engines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ENGINES", [Natural(), System()])


def test_the_first_ten_differ_and_the_favourite_goes_first() -> None:
    found, states = registry.search(Wanted("en"))
    assert states == {"natural": SourceState(True), "system": SourceState(True)}

    ten = registry.varied(found, 10, tone="scary", favourites=["natural:7"])

    assert ten[0].id == "natural:7"
    assert 4 <= sum(voice.gender == "f" for voice in ten) <= 6
    assert len({voice.styles for voice in ten}) >= 7
    assert "system:David" not in {voice.id for voice in ten}
    assert registry.varied(found, 100)[-1].id == "system:David"


def test_searching() -> None:
    found, _ = registry.search(Wanted("en", gender="m", search="LIVELY"))
    assert found
    assert {(voice.gender, voice.styles) for voice in found} == {("m", ("lively",))}


def test_a_source_without_a_voice_for_the_language() -> None:
    found, states = registry.search(Wanted("nl"))
    assert [voice.id for voice in found] == ["system:Xander"]
    assert states["natural"] == SourceState(False, "voice_none")
    engine_and_voice = registry.find("natural:gone", "nl")
    assert engine_and_voice is not None
    assert engine_and_voice[1].id == "system:Xander"
