"""Who may do what at the same time, without any real work."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator

import pytest

from trendknip import disk
from trendknip.db.models import Source
from trendknip.errors import JobCancelled
from trendknip.importers import refusals, website_of
from trendknip.importers.ytdlp_engine import InUse
from trendknip.jobs import lanes as lanes_module
from trendknip.jobs.lanes import (
    FRAMING,
    NOTHING,
    PREPARE,
    SPEECH,
    SPEECH_AND_ON,
    Lanes,
    Need,
    ask_server,
    download_from,
)
from trendknip.providers import limits


class Worker:
    """A job that takes a place and keeps it until it is told to let go."""

    def __init__(self, lanes: Lanes, name: str, need: Need, *, alone: bool = False) -> None:
        self.inside, self.waits = threading.Event(), threading.Event()
        self.release, self.cancel = threading.Event(), threading.Event()
        self.cancelled = False
        self.name = name
        if name not in lanes._turn:
            lanes.join(name)

        def run() -> None:
            try:
                with lanes.enter(
                    name, need, alone=alone, cancelled=self.cancel.is_set, on_wait=self.waits.set
                ):
                    self.inside.set()
                    self.release.wait(10)
            except JobCancelled:
                self.cancelled = True

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        until(lambda: self.inside.is_set() or self.waits.is_set())

    def stop(self) -> None:
        self.release.set()
        self.thread.join(5)
        assert not self.thread.is_alive()


def until(condition: Callable[[], bool], timeout_s: float = 5) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.005)


@pytest.fixture
def lanes(monkeypatch: pytest.MonkeyPatch) -> Lanes:
    monkeypatch.setattr(lanes_module, "DOWNLOAD_PAUSE_S", 0.0)
    return Lanes()


def test_the_limits(lanes: Lanes) -> None:
    """One download per website, three together, and everything else next to that."""
    a = Worker(lanes, "a", download_from("youtube"))
    b = Worker(lanes, "b", download_from("youtube"))
    others = [Worker(lanes, f"d{n}", download_from(f"site{n}.org")) for n in range(3)]
    light = [Worker(lanes, f"p{n}", PREPARE) for n in range(3)]
    heavy = [Worker(lanes, f"c{n}", SPEECH) for n in range(2)]
    cloud = [Worker(lanes, f"s{n}", ask_server("https://ai", jobs=2)) for n in range(3)]
    home = Worker(lanes, "h", ask_server("http://home", jobs=1))
    free = Worker(lanes, "n", NOTHING)

    def inside(workers: list[Worker]) -> list[bool]:
        return [worker.inside.is_set() for worker in workers]

    assert inside([a, b, *others]) == [True, False, True, True, False]
    assert inside(light) == [True, True, False]
    assert inside(heavy) == [True, False]
    assert inside(cloud) == [True, True, False]
    assert inside([home, free]) == [True, True]

    a.stop()
    assert b.inside.wait(5)  # it was first, and its website is free now
    assert not others[2].inside.is_set()
    for worker in (b, *others, *light, *heavy, *cloud, home, free):
        worker.stop()
    assert lanes._held == lanes._waiting == []


def test_first_come_first_served(lanes: Lanes) -> None:
    for name in ("a", "b", "c", "d"):
        lanes.join(name)
    busy = Worker(lanes, "a", SPEECH)
    # They arrive in another order than the user started them.
    d, c, b = (Worker(lanes, name, SPEECH) for name in ("d", "c", "b"))
    assert lanes.put_first("d")
    order = []
    for expected in (d, b, c):
        busy.stop()
        assert expected.inside.wait(5)
        order.append([w.inside.is_set() for w in (b, c, d)].count(True))
        busy = expected
    busy.stop()
    assert order == [1, 2, 3]
    assert not lanes.put_first("unknown")


def test_what_is_nearly_done_goes_before_a_new_video(lanes: Lanes) -> None:
    for name in ("a", "b", "c"):
        lanes.join(name)
    busy = Worker(lanes, "a", SPEECH)
    speech = Worker(lanes, "b", SPEECH)
    framing = Worker(lanes, "c", FRAMING)
    busy.stop()
    assert framing.inside.wait(5)
    assert not speech.inside.is_set()
    framing.stop()
    lanes.leave("c")  # that was its last clip
    assert speech.inside.wait(5)
    # But what the user puts first is first.
    framing, wanted = Worker(lanes, "c", FRAMING), Worker(lanes, "a", SPEECH)
    lanes.put_first("a")
    speech.stop()
    assert wanted.inside.wait(5)
    wanted.stop()
    framing.stop()


def test_the_computer_is_kept_for_a_job_that_comes_back(
    lanes: Lanes, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = Worker(lanes, "a", SPEECH_AND_ON)
    second = Worker(lanes, "b", SPEECH)
    first.stop()
    time.sleep(0.3)  # choosing the moments
    assert not second.inside.is_set()
    framing = Worker(lanes, "a", FRAMING)
    assert framing.inside.is_set()
    framing.stop()
    lanes.leave("a")
    assert second.inside.wait(5)
    second.stop()

    # A job that fails meanwhile, or takes too long, keeps nobody waiting.
    first, second = Worker(lanes, "a", SPEECH_AND_ON), Worker(lanes, "b", SPEECH)
    first.stop()
    lanes.leave("a")
    assert second.inside.wait(5)
    second.stop()
    monkeypatch.setattr(lanes_module, "COMES_BACK_S", 0.3)
    first, second = Worker(lanes, "a", SPEECH_AND_ON), Worker(lanes, "b", SPEECH)
    first.stop()
    assert second.inside.wait(5)
    second.stop()


def test_cancel_while_waiting(lanes: Lanes) -> None:
    a, b, c = (Worker(lanes, name, SPEECH) for name in "abc")
    begin = time.monotonic()
    b.cancel.set()
    b.thread.join(5)
    assert time.monotonic() - begin < 1
    assert b.cancelled
    a.stop()
    assert c.inside.wait(5)
    c.stop()


def test_a_suspect_works_alone_and_is_not_starved(lanes: Lanes) -> None:
    normal = Worker(lanes, "a", PREPARE)
    download = Worker(lanes, "x", download_from("youtube"))
    suspect = Worker(lanes, "b", NOTHING, alone=True)
    later = Worker(lanes, "c", PREPARE)
    # The prepare lane has room, but going in first would make the suspect wait forever.
    assert not suspect.inside.is_set()
    assert not later.inside.is_set()
    normal.stop()
    assert suspect.inside.wait(5)
    assert not later.inside.is_set()
    another = Worker(lanes, "y", download_from("example.org"))
    assert another.inside.is_set()  # downloads run in a process of their own
    suspect.stop()
    assert later.inside.wait(5)
    for worker in (download, another, later):
        worker.stop()


def test_a_website_that_refuses_is_left_alone(
    lanes: Lanes, initialised_db: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(refusals, "PAUSE_S", 0.5)
    refusals.refused("youtube")
    begin = time.monotonic()
    waiting = Worker(lanes, "b", download_from("youtube"))
    other = Worker(lanes, "c", download_from("example.org"))
    assert other.inside.is_set()
    assert (lanes.website_for("b"), lanes.website_for("c")) == ("youtube", "")
    assert waiting.inside.wait(5)
    assert time.monotonic() - begin > 0.4
    waiting.stop()
    other.stop()


def test_a_suspect_that_waits_for_a_rest_holds_up_nobody(lanes: Lanes, initialised_db: int) -> None:
    youtube = download_from("youtube")
    refusals.refused("youtube")
    suspect = Worker(lanes, "a", youtube, alone=True)
    other = Worker(lanes, "b", download_from("example.org"))
    assert other.inside.is_set()
    assert not suspect.inside.is_set()
    suspect.cancel.set()
    for worker in (suspect, other):
        worker.stop()


def test_a_short_rest_between_downloads(lanes: Lanes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lanes_module, "DOWNLOAD_PAUSE_S", 0.4)
    youtube = download_from("youtube")
    Worker(lanes, "a", youtube).stop()
    begin = time.monotonic()
    second = Worker(lanes, "b", youtube)
    assert second.inside.wait(5)
    assert time.monotonic() - begin > 0.2
    second.stop()


def test_ytdlp_is_only_replaced_when_nobody_uses_it() -> None:
    in_use = InUse()
    assert in_use.join() and in_use.join()
    assert not in_use.acquire()
    in_use.leave()
    assert in_use.locked()
    in_use.leave()
    assert not in_use.locked()
    assert in_use.acquire()
    assert not in_use.join() and not in_use.acquire()
    in_use.release()
    assert in_use.join()


async def test_open_questions_are_counted_for_all_projects() -> None:
    """Every project has its own event loop, so this has to work across threads."""
    import asyncio

    open_now, most = 0, 0
    lock = threading.Lock()

    async def ask() -> None:
        nonlocal open_now, most
        async with limits.slot("https://ai", 3):
            with lock:
                open_now += 1
                most = max(most, open_now)
            await asyncio.sleep(0.02)
            with lock:
                open_now -= 1

    async def project() -> None:
        await asyncio.gather(*(ask() for _ in range(6)))

    threads = [threading.Thread(target=lambda: asyncio.run(project())) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        await asyncio.to_thread(thread.join)
    assert most == 3
    assert limits._asking["https://ai"] == 0


@pytest.fixture
def drive(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    usage = type("Usage", (), {"free": 1000})()
    monkeypatch.setattr(disk.shutil, "disk_usage", lambda _: usage)
    yield
    assert not disk._promises


def test_room_that_others_still_need(tmp_path, drive: None) -> None:
    with disk.promise(tmp_path / "not there yet", 600) as first:
        assert disk.free(tmp_path) == 400
        with disk.promise(tmp_path, 300) as second:
            # Earlier work goes first. Otherwise two that start together both give up.
            assert disk.free(tmp_path, before=first) == 1000
            assert disk.free(tmp_path, before=second) == 400
            assert disk.free(tmp_path) == 100
            first.left = 100  # most of it is on the disk now
            assert disk.free(tmp_path) == 600
    assert disk.free(tmp_path) == 1000


@pytest.mark.parametrize(
    ("url", "website"),
    [
        ("https://m.example.com/1", "example.com"),
        ("https://93.184.216.34/v.mp4", "93.184.216.34"),
        ("https://8.8.216.34/v.mp4", "8.8.216.34"),
        ("https://[2606:4700::1111]/v.mp4", "2606:4700::1111"),
    ],
)
def test_the_name_of_a_website(url: str, website: str) -> None:
    source = Source(id="s", type="youtube", path="", title="", url=url)
    assert website_of(source) == website
