"""The error report must never give away keys, titles, transcripts, or folders."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config, logs, paths, reports
from trendknip.db import store
from trendknip.db.models import Clip, Job, Source, Transcript, new_id

SECRETS = {
    "pexels_api_key": "sk-ant-planted-1111",
    "youtube_api_key": "AIzaPlanted2222222222222222",
    # No recognisable shape, so only the comparison with the keyring can catch it.
    "postiz_api_key": "3f9c-planted-postiz",
}
TITLE = "Interview met Pietje Puk"
FILENAME = "vakantie oma 2026.mov"
TRANSCRIPT = "gisteren heb ik de sleutel onder de mat gelegd"
WISHES = "liefst momenten over mijn scheiding"
TOPIC = "leven met een burn-out"

PRIVATE = [
    *SECRETS.values(),
    *(TITLE, "Pietje", FILENAME, "vakantie", "oma"),
    *("sleutel onder de mat", "scheiding", "burn-out"),
    *("jan.jansen", "Jansen", "privé", "postiz.jansen.example"),
    *("dQw4w9WgXcQ", "Verwijderde titel", "example.com", "Pietersen"),
]


@pytest.fixture
def client(
    trendknip_home: Path, fake_keyring: Any, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


@pytest.fixture
def private_data(client: TestClient) -> None:
    for name, value in SECRETS.items():
        address = "https://postiz.jansen.example" if name.startswith("postiz") else None
        config.set_secret(name, value, address)
    settings = config.load()
    settings.clips.extra_instructions = WISHES
    settings.clips.channel_topic = TOPIC
    settings.export.directory = "/Users/jan.jansen/privé/clips"
    settings.export.filename_pattern = "Jansen_{title}"
    settings.publish.postiz_url = "https://postiz.jansen.example"
    settings.whisper.model = "/Users/jan.jansen/model"
    settings.provider("ollama").model = "large:7b"
    config.save(settings)

    source = store.create_source(
        Source(id=new_id(), type="upload", path="/x", title=TITLE, filename=FILENAME)
    )
    job = store.create_job(Job(id=new_id(), source_id=source.id, status="failed"))
    store.replace_clips(
        job.id, [Clip(id=new_id(), job_id=job.id, start_s=0, end_s=9, title="Kort", hook="Oma")]
    )
    transcript = paths.root() / "transcript.json"
    transcript.write_text(
        json.dumps({"words": [{"text": word, "start": 0, "end": 1} for word in TRANSCRIPT.split()]})
    )
    store.upsert_transcript(Transcript(job_id=job.id, json_path=str(transcript)))


MESSAGES = [
    f"Using key {SECRETS['pexels_api_key']}",
    f"Postiz answered 401 for {SECRETS['postiz_api_key']}",
    f"GET https://www.googleapis.com/youtube/v3/videos?id=dQw4w9WgXcQ&key={SECRETS['youtube_api_key']}",
    f"Starting job 12ab ({TITLE}).",
    f"Title was {TITLE.upper()} today",
    "ERROR: [youtube] abcdefghijk: Clip van Piet Pietersen is gone",
    "yt-dlp stopped with video_unavailable: claim by Piet Pietersen",
    "ExtractorError: claim by Piet Pietersen",
    "Starting job 34cd (Verwijderde titel).",
    "Could not parse 'Verwijderde titel'",
    f"Asked about a channel on {TOPIC}",
    f"Sampled 12 observations from {FILENAME}.",
    "Could not open /Users/jan.jansen/privé/clips: denied",
    r"Could not open C:\Users\Jan Jansen\Videos: denied",
    "Model said: heb ik de sleutel onder de mat, right?",
    "Mail jan.jansen@example.com for help",
]


def write_log(*messages: str, extra: str = "") -> None:
    stamp = "2026-12-30 10:00:00,000 WARNING trendknip.jobs.queue: "
    text = "".join(f"{stamp}{message}\n" for message in messages) + extra
    (paths.logs_dir() / logs.LOG_NAME).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("message", MESSAGES)
def test_each_private_message(private_data: None, message: str) -> None:
    write_log(message, "All fine.")
    report = reports.build()
    for private in PRIVATE:
        assert private.lower() not in report.lower(), private
    # The entry itself stays: time, level, and part of the app still help.
    assert report.count("WARNING trendknip.jobs.queue: ") == 2
    assert "All fine." in report


def test_report_file(client: TestClient, private_data: None, tmp_path: Path) -> None:
    write_log(*MESSAGES)
    target = tmp_path / "report.txt"
    assert client.post("/api/reports", json={"path": str(target)}).status_code == 204

    report = target.read_text("utf-8")
    for private in PRIVATE:
        assert private.lower() not in report.lower(), private
    for useful in (
        f"TrendKnip: {app_module.__version__}",
        "faster-whisper: ",
        "FFmpeg: ",
        "active_provider: quick",
        "providers.ollama.model: large:7b",
        "whisper.model: [filled in]",
        "export.directory: [filled in]",
        "export.crf: 18",
        "key pexels_api_key: True",
        "key pixabay_api_key: False",
        "failed",
    ):
        assert useful in report


def test_new_text_setting_is_left_out_by_default() -> None:
    settings = {"publish": {"new_field": "Jansen", "enabled": True}, "active_provider": "quick"}
    assert reports._settings_lines(settings) == [
        "publish.new_field: [filled in]",
        "publish.enabled: True",
        "active_provider: quick",
    ]


def test_traceback_keeps_only_its_shape(client: TestClient, trendknip_home: Path) -> None:
    logs.configure()
    try:
        logging.getLogger("trendknip.test").exception(
            "Job failed.", exc_info=_error(f"bad title {TITLE}\nMetadata:\n  title : {TITLE}")
        )
    finally:
        logging.basicConfig(force=True)
    report = reports.build()
    assert "Job failed.\nTraceback (most recent call last):\n" in report
    assert "test_reports.py:" in report
    assert "\nValueError\n" in report
    assert "Pietje" not in report
    assert str(Path(__file__).parent) not in report


def _error(message: str) -> Exception:
    try:
        raise ValueError(message)
    except ValueError as exc:
        return exc


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        ("/Applications/T.app/site-packages/httpx/_client.py", "httpx/_client.py"),
        (r"C:\Users\Jan\T\trendknip\jobs\queue.py", "trendknip/jobs/queue.py"),
        ("/Users/jan/python3.12/json/decoder.py", "decoder.py"),
    ],
)
def test_source_paths_lose_their_folder(path: str, shown: str) -> None:
    assert reports._module_path(path) == shown


def test_ordinary_messages_stay_readable(client: TestClient) -> None:
    messages = [
        "Downloading face_landmarker.task (~3.6 MB)...",
        "Produced 8 final clips.",
        "Reading and/or writing took 1/3 s.",
    ]
    write_log(*messages)
    report = reports.build()
    for message in messages:
        assert message in report


def test_refuses_to_replace_another_file(client: TestClient) -> None:
    response = client.post("/api/reports", json={"path": str(paths.config_path())})
    assert (response.status_code, response.json()["detail"]["code"]) == (422, "wrong_file_type")
