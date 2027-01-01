"""Model downloads: verified, resumable, cancellable, and shared."""

from __future__ import annotations

import hashlib
import shutil
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fake_http import FakeService, Reply, Request, serve

from trendknip import disk, models
from trendknip.errors import JobCancelled, Space
from trendknip.models import ModelDownloadError, ModelFile, ModelSpec

CONTENT = {
    "config.json": b"{}",
    "voices/list/one.json": b"[1]",
    "model.bin": bytes(range(256)) * 20_000,
}


def answer(request: Request) -> Reply:
    data = CONTENT[request.path.strip("/")]
    if wanted := request.headers.get("range"):
        start = int(wanted.removeprefix("bytes=").rstrip("-"))
        return Reply(206, data[start:])
    return Reply(body=data)


Use = Callable[[Callable[[Request], Reply]], FakeService]


@pytest.fixture
def service(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Use]:
    """Register a small model that is served by the given function."""
    monkeypatch.setattr(models, "_downloads", {})
    with pytest.MonkeyPatch.context() as patch:
        running = []

        def use(handler: Callable[[Request], Reply]) -> FakeService:
            context = serve(handler)
            fake = context.__enter__()
            running.append(context)
            files = tuple(
                ModelFile(name, f"{fake.url}/{name}", len(data), hashlib.sha256(data).hexdigest())
                for name, data in CONTENT.items()
            )
            patch.setitem(models.MODELS, "test", ModelSpec("test", "speech", files))
            return fake

        yield use
        for context in running:
            context.__exit__(None, None, None)


def installed_files() -> dict[str, bytes]:
    folder = models.model_path("test")
    found = [path for path in folder.rglob("*") if path.is_file()]
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in found}


def slowly(request: Request) -> Reply:
    """Send the large file for as long as the client listens."""
    if request.path != "/model.bin":
        return answer(request)

    def pieces() -> Iterator[bytes]:
        for start in range(0, len(CONTENT["model.bin"]), 2**20):
            yield CONTENT["model.bin"][start : start + 2**20]
            time.sleep(0.3)

    return Reply(body=pieces())


def test_download(service: Use) -> None:
    fake = service(answer)
    assert not models.is_installed("test")
    seen: list[float] = []
    folder = models.ensure("test", on_progress=seen.append)
    assert installed_files() == CONTENT
    assert models.is_installed("test")
    assert folder == models.model_path("test")
    assert seen == sorted(seen)
    assert models.current_download("test") is None

    models.ensure("test")
    assert len(fake.requests) == 3, "an installed model must not be fetched again"


def test_a_changed_file_is_refused(service: Use) -> None:
    def tampered(request: Request) -> Reply:
        data = CONTENT[request.path.strip("/")]
        return Reply(body=b"x" * len(data))

    service(tampered)
    with pytest.raises(ModelDownloadError, match="checksum") as caught:
        models.ensure("test")
    assert caught.value.code == "model_download_failed"
    assert not models.is_installed("test")
    failed = models.current_download("test")
    assert failed is not None and failed.error is not None


def test_a_broken_connection_continues_where_it_stopped(service: Use) -> None:
    half = len(CONTENT["model.bin"]) // 2

    def breaks_once(request: Request) -> Reply:
        if request.path == "/model.bin" and "range" not in request.headers:
            return Reply(body=iter([CONTENT["model.bin"][:half]]))
        return answer(request)

    fake = service(breaks_once)
    with pytest.raises(ModelDownloadError, match="before model.bin was complete"):
        models.ensure("test")
    models.ensure("test")
    assert fake.requests[-1].headers["range"] == f"bytes={half}-"
    assert installed_files() == CONTENT


def test_a_server_without_ranges_starts_over(service: Use) -> None:
    def ignores_range(request: Request) -> Reply:
        return Reply(body=CONTENT[request.path.strip("/")])

    service(ignores_range)
    partial = models.MODELS["test"].partial_folder
    partial.mkdir(parents=True)
    (partial / "model.bin").write_bytes(b"something else")
    models.ensure("test")
    assert installed_files() == CONTENT


@pytest.mark.parametrize("status", [404, 500])
def test_server_errors(service: Use, status: int) -> None:
    service(lambda _: Reply(status))
    with pytest.raises(ModelDownloadError):
        models.ensure("test")


def test_full_disk(service: Use, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = service(answer)
    usage = shutil._ntuple_diskusage(total=10, used=9, free=1)  # type: ignore[attr-defined]
    monkeypatch.setattr(shutil, "disk_usage", lambda _: usage)
    with pytest.raises(ModelDownloadError) as caught:
        models.ensure("test")
    assert caught.value.code == "disk_full"
    assert caught.value.space is not None
    size = sum(map(len, CONTENT.values()))
    assert caught.value.space == Space(size + disk.RESERVE_BYTES, 1)
    assert fake.requests == []


def test_cancel_keeps_what_was_received(service: Use) -> None:
    service(slowly)
    received = models.MODELS["test"].partial_folder / "model.bin"
    with pytest.raises(JobCancelled):
        models.ensure("test", cancelled=lambda: received.is_file() and received.stat().st_size > 0)
    download = models.current_download("test")
    if download is not None:
        assert download.finished.wait(2)
        assert download.error is None
    assert (models.MODELS["test"].partial_folder / "model.bin").stat().st_size > 0
    assert not models.is_installed("test")


def test_a_job_joins_a_download_and_does_not_stop_it(service: Use) -> None:
    fake = service(slowly)
    download, started_here = models.start_download("test")
    assert started_here
    with pytest.raises(JobCancelled):
        models.ensure("test", cancelled=lambda: True)
    assert not download.cancel.is_set()
    models.ensure("test")
    assert installed_files() == CONTENT
    assert len(fake.requests) == 3


def test_remove_stops_a_download_and_cleans_up(service: Use) -> None:
    service(slowly)
    download, _ = models.start_download("test")
    time.sleep(0.2)
    models.remove("test")
    assert download.finished.is_set()
    assert not models.MODELS["test"].partial_folder.exists()
    assert models.current_download("test") is None


def test_remove_an_installed_model(service: Use) -> None:
    service(answer)
    models.ensure("test")
    models.remove("test")
    assert not models.is_installed("test")


def test_a_damaged_model_counts_as_missing(service: Use) -> None:
    service(answer)
    path = models.ensure("test") / "model.bin"
    path.write_bytes(b"short")
    assert not models.is_installed("test")
    models.ensure("test")
    assert installed_files() == CONTENT


class TestCatalogue:
    def test_every_file_is_pinned(self) -> None:
        for spec in models.MODELS.values():
            for file in spec.files:
                assert file.url.startswith("https://")
                assert "/main/" not in file.url
                assert len(file.sha256) == 64
                assert file.size > 0

    def test_whisper_finds_everything_it_reads(self) -> None:
        for spec in models.SPEECH_MODELS:
            names = {file.name for file in spec.files}
            assert {"config.json", "model.bin", "tokenizer.json"} <= names
            assert names & {"vocabulary.txt", "vocabulary.json"}

    @pytest.mark.parametrize(
        ("gigabytes", "cores", "vram_mb", "expected"),
        [
            (32, 16, 12_288, "large-v3"),
            (16, 8, 4_096, "large-v3-turbo"),
            (16, 8, 2_048, "large-v3-turbo"),
            (16, 8, None, "large-v3-turbo"),
            (16, 4, None, "small"),
            (8, 8, None, "small"),
            (4, 8, None, "base"),
            (16, 2, None, "base"),
        ],
    )
    def test_recommendation(
        self, gigabytes: int, cores: int, vram_mb: int | None, expected: str
    ) -> None:
        memory = gigabytes * 1024**3
        assert models.recommend(memory_bytes=memory, cores=cores, vram_mb=vram_mb) == expected
