"""The app gets the voices by itself. The server here is a small one of the test."""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fake_http import Reply, Request, serve

from trendknip import activity, config, db, disk, models, paths
from trendknip.create import readings
from trendknip.create.voices import fetching, local
from trendknip.create.voices.base import VoiceError
from trendknip.errors import JobCancelled
from trendknip.models import ModelDownloadError, ModelFile, ModelSpec

SIZE = 100_000
IDS = ("kitten", "supertonic", "pokka")


class Host:
    """Serves one file for each set, and does what the test wants."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.ranges: list[str] = []
        self.offline = False
        #: Names of files that stop halfway until this is set.
        self.slow: dict[str, threading.Event] = {}

    def __call__(self, request: Request) -> Reply:
        name = request.path.strip("/")
        self.asked.append(name)
        if self.offline:
            return Reply(503)
        data = content(name)
        start = 0
        if wanted := request.headers.get("range"):
            self.ranges.append(f"{name} {wanted}")
            start = int(wanted.removeprefix("bytes=").rstrip("-"))

        def pieces() -> Iterator[bytes]:
            half = max(start, len(data) // 2)
            yield data[start:half]
            if go := self.slow.get(name):
                while not go.wait(0.02) and half < SIZE - 1000:
                    yield data[half : half + 20]
                    half += 20
            yield data[half:]

        return Reply(206 if start else 200, pieces() if name in self.slow else data[start:])


def content(name: str) -> bytes:
    return name.encode().ljust(20, b".") * (SIZE // 20)


@pytest.fixture
def host(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Host]:
    paths.ensure_layout()
    db.init()
    monkeypatch.setattr(models, "_downloads", {})
    monkeypatch.setattr(models, "_CHUNK", 20)
    monkeypatch.setattr(fetching, "POLL_S", 0.01)
    monkeypatch.setattr(fetching, "FIRST_PAUSE_S", 0.05)
    made = Host()
    with serve(made) as service:
        for name in (*IDS, "speech"):
            model = name if name == "speech" else f"voices-{name}"
            data = content(name)
            file = ModelFile("x", f"{service.url}/{name}", SIZE, hashlib.sha256(data).hexdigest())
            kind = "speech" if name == "speech" else "voice"
            monkeypatch.setitem(models.MODELS, model, ModelSpec(model, kind, (file,)))  # type: ignore[arg-type]
        yield made


@pytest.fixture
def fetcher(host: Host, monkeypatch: pytest.MonkeyPatch) -> Iterator[fetching.Fetcher]:
    monkeypatch.delenv(fetching.ENV_OFF)
    one = fetching.Fetcher()
    monkeypatch.setattr(fetching, "fetcher", one)
    yield one
    for event in host.slow.values():
        event.set()
    one.stop()


def until(condition: Callable[[], bool]) -> None:
    for _ in range(1000):
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("It took too long.")


def states(fetcher: fetching.Fetcher) -> list[str]:
    return [fetcher.status(one).state for one in local.SETS]


def there(*names: str) -> bool:
    return all(models.is_installed(f"voices-{name}") for name in names)


def test_all_of_them_smallest_first(host: Host, fetcher: fetching.Fetcher) -> None:
    assert states(fetcher) == ["queued"] * 3
    fetcher.start()
    until(lambda: there(*IDS))
    assert host.asked == list(IDS)
    until(lambda: states(fetcher) == ["ready"] * 3)


def test_the_tests_do_not_download(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    one = fetching.Fetcher()
    one.start()
    assert one._thread is None


def test_it_goes_on_where_it_was_when_the_app_closed(
    host: Host, fetcher: fetching.Fetcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    host.slow["kitten"] = threading.Event()
    fetcher.start()
    until(lambda: fetcher.status(local.KITTEN).progress >= 0.5)
    assert states(fetcher)[0] == "coming"
    # Nothing that the closing app has to ask about, or that an app update waits for.
    assert activity.current() == []
    fetcher.stop()
    assert not there("kitten")
    host.slow.pop("kitten").set()

    monkeypatch.setattr(models, "_downloads", {})
    again = fetching.Fetcher()
    assert again.status(local.KITTEN).progress >= 0.5
    again.start()
    until(lambda: there("kitten"))
    again.stop()
    assert int(host.ranges[0].removeprefix("kitten bytes=").rstrip("-")) >= SIZE // 2


def test_without_internet_it_tries_again_with_longer_pauses(
    host: Host, fetcher: fetching.Fetcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    host.offline = True
    fetcher.start()
    until(lambda: host.asked.count("kitten") >= 3)
    until(lambda: states(fetcher) == ["retrying"] * 3)
    host.offline = False
    until(lambda: there(*IDS))

    trouble = fetching._Trouble(time.monotonic() - 40, 2)
    monkeypatch.setattr(fetching, "FIRST_PAUSE_S", 15.0)
    fetcher._trouble["kitten"] = trouble
    assert not fetcher._rests("kitten")  # 30 seconds
    trouble.times = 9
    assert fetcher._rests("kitten")
    fetcher._waited_for.append("kitten")
    assert not fetcher._rests("kitten"), "a video that waits is tried sooner"
    fetcher._waited_for.clear()


def test_a_speech_model_goes_first(host: Host, fetcher: fetching.Fetcher) -> None:
    host.slow = {"kitten": threading.Event(), "speech": threading.Event()}
    fetcher.start()
    until(lambda: fetcher.status(local.KITTEN).progress >= 0.5)
    models.start_download("speech")
    until(lambda: states(fetcher)[0] == "queued")
    host.slow.pop("kitten").set()
    time.sleep(0.1)
    assert not there("kitten")
    host.slow["speech"].set()
    until(lambda: there(*IDS))


def test_a_chosen_voice_goes_first(host: Host, fetcher: fetching.Fetcher) -> None:
    host.slow["kitten"] = threading.Event()
    fetcher.start()
    until(lambda: fetcher.status(local.KITTEN).progress >= 0.5)
    fetcher.put_first("pokka")
    until(lambda: there("pokka"))
    assert not there("kitten")
    assert host.asked[:2] == ["kitten", "pokka"]
    host.slow.pop("kitten").set()
    until(lambda: there(*IDS))


def test_what_the_user_deletes_stays_away(host: Host, fetcher: fetching.Fetcher) -> None:
    fetching.forget("supertonic")
    fetcher.start()
    until(lambda: there("kitten", "pokka"))
    time.sleep(0.05)
    assert host.asked == ["kitten", "pokka"]
    assert states(fetcher)[1] == "away"
    fetching.ask_for(["supertonic"])
    until(lambda: there("supertonic"))


def test_deleting_it_while_it_comes(host: Host, fetcher: fetching.Fetcher) -> None:
    host.slow["kitten"] = threading.Event()
    fetcher.start()
    until(lambda: fetcher.status(local.KITTEN).progress >= 0.5)
    fetching.forget("kitten")
    models.remove("voices-kitten")
    until(lambda: there("supertonic", "pokka"))
    assert states(fetcher)[0] == "away"
    assert fetcher.status(local.KITTEN).progress == 0


def test_with_the_switch_off_only_what_the_user_asks(host: Host, fetcher: fetching.Fetcher) -> None:
    def off(settings: config.Settings) -> config.Settings:
        settings.create.auto_voices = False
        return settings

    config.update(off)
    fetcher.start()
    time.sleep(0.05)
    assert (host.asked, states(fetcher)) == ([], ["away"] * 3)
    fetching.ask_for(["pokka"])
    until(lambda: there("pokka"))
    assert host.asked == ["pokka"]


def test_a_disk_that_is_too_full(
    host: Host, fetcher: fetching.Fetcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    free = [2_000_000_000]
    monkeypatch.setattr(disk, "free", lambda *_, **__: free[0])
    fetcher.start()
    until(lambda: states(fetcher) == ["no_space"] * 3)
    space = fetcher.status(local.KITTEN).space
    assert space and space.needed_bytes == fetching.SPARE_BYTES + SIZE
    assert host.asked == []

    # A video that needs it may use more of the disk, but not the last part.
    fetcher.wait_for(local.KITTEN, lambda _: None, lambda: False)
    assert there("kitten")
    assert host.asked == ["kitten"]
    free[0] = 1000
    with pytest.raises(ModelDownloadError) as caught:
        fetcher.wait_for(local.POKKA, lambda _: None, lambda: False)
    assert caught.value.code == "disk_full"
    free[0] = 9_000_000_000
    until(lambda: there(*IDS))


def test_a_video_waits_for_its_voice(host: Host, fetcher: fetching.Fetcher) -> None:
    host.slow["supertonic"] = threading.Event()
    seen: list[float] = []
    stop = [False]

    def tell(progress: float) -> None:
        seen.append(progress)
        if progress >= 0.5 and len(seen) > 3:
            stop[0] = True

    fetcher.start()
    with pytest.raises(JobCancelled):
        fetcher.wait_for(local.SUPERTONIC, tell, lambda: stop[0])
    assert seen == sorted(seen)
    assert seen[-1] >= 0.5
    host.slow["supertonic"].set()
    fetcher.wait_for(local.SUPERTONIC, tell, lambda: False)
    assert there("supertonic")
    fetching.forget("pokka")
    if not there("pokka"):
        with pytest.raises(VoiceError) as caught:
            fetcher.wait_for(local.POKKA, tell, lambda: False)
        assert caught.value.code == "voice_model_missing"


def test_no_reading_ahead_before_the_rules_were_accepted(
    host: Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(models, "is_installed", lambda _: True)
    assert [fetching.usable(one) for one in local.SETS] == [True, False, True]
    assert readings.usable is fetching.usable
    fetching.accept_terms(["supertonic"])
    assert all(fetching.usable(one) for one in local.SETS)
