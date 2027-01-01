"""Nothing in the app can lead to a bill, and what an older version left behind still loads."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config, paths
from trendknip import db as database
from trendknip.create.voices import registry
from trendknip.db import creation_store, schema
from trendknip.db.migrations import free_only

ROOT = Path(__file__).parents[2]
GONE_HOSTS = re.compile(
    r"api\.openai\.com|platform\.openai\.com|api\.anthropic\.com|console\.anthropic\.com"
    r"|generativelanguage\.googleapis\.com|aistudio\.google\.com|platform\.claude\.com|elevenlabs\.io|api\.postiz\.com/public|platform\.postiz\.com"
)


@pytest.fixture
def client(
    trendknip_home: object, fake_keyring: object, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def load(**old: Any) -> config.Settings:
    paths.ensure_layout()
    paths.config_path().write_text(json.dumps({"version": 2, **old}), encoding="utf-8")
    settings = config.load()
    assert not paths.config_path().with_name("config.json.bad").exists(), "it was dropped loudly"
    return settings


@pytest.mark.parametrize("name", ["anthropic", "openai", "gemini"])
def test_an_ai_that_is_gone_becomes_no_ai(name: str) -> None:
    providers = {name: {"model": "m", "base_url": None}, "ollama": {"model": "small:7b"}}
    settings = load(active_provider=name, providers=providers, clips={"max_clips": 3})
    assert settings.active_provider == "quick"
    assert set(settings.providers) == {"ollama"}
    assert settings.provider("ollama").model == "small:7b"
    assert settings.clips.max_clips == 3


@pytest.mark.parametrize(
    "voice", ["elevenlabs:abcdefgh12345678/0123", "gemini:voice_abc123", "gemini:Kore"]
)
def test_a_voice_that_is_gone(voice: str) -> None:
    create = {
        "voices": {"en": voice, "nl": "system:Xander"},
        "favourite_voices": [voice, "system:x"],
    }
    settings = load(create=create).create
    assert (settings.voices.en, settings.voices.nl) == (None, "system:Xander")
    assert settings.favourite_voices == ["system:x"]
    assert registry.is_gone(voice)
    assert not registry.is_gone("system:Xander")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (["ai_video"], ["pixabay"]),
        (["ai_image", "drawn"], ["pixabay", "drawn"]),
        (["ai_video", "pexels"], ["pexels"]),
        (["drawn"], ["drawn"]),
    ],
)
def test_pictures_that_are_gone(before: list[str], after: list[str]) -> None:
    create = {"pictures": before, "image_service": "openai"}
    assert load(create=create).create.pictures == after


def test_the_service_of_postiz_becomes_an_own_server_without_address(fake_keyring: Any) -> None:
    # So old that the key does not say where it belongs.
    fake_keyring.set_password(config.KEYRING_SERVICE, "postiz_api_key", "cloud-key")
    own = "https://postiz.example"
    settings = load(publish={"postiz_mode": "cloud", "postiz_url": own})
    assert settings.address_for("postiz_api_key") is None
    assert config.get_secret("postiz_api_key", own) is None
    assert config.old_secrets() == ["postiz_api_key"]

    settings = load(publish={"postiz_mode": "self_hosted", "postiz_url": own})
    assert settings.address_for("postiz_api_key") == own


def test_old_keys_are_shown_until_the_user_removes_them(
    client: TestClient, fake_keyring: Any
) -> None:
    assert client.get("/api/settings").json()["old_keys"] == []
    for name in config.OLD_SECRET_NAMES:
        fake_keyring.set_password(config.KEYRING_SERVICE, name, f"https://x.example {name}-SECRET")
    cloud = "https://api.postiz.com cloud-SECRET"
    fake_keyring.set_password(config.KEYRING_SERVICE, "postiz_api_key", cloud)

    answer = client.get("/api/settings")

    everything = [*config.OLD_SECRET_NAMES, "postiz_api_key"]
    assert answer.json()["old_keys"] == everything
    assert "SECRET" not in answer.text
    # A new one of a service that is gone is not taken.
    refused = client.put("/api/settings/secrets/openai", json={"value": "sk-x"})
    assert refused.status_code == 404
    for name in everything:
        assert client.delete(f"/api/settings/secrets/{name}").status_code == 204
    assert client.get("/api/settings").json()["old_keys"] == []
    for name in everything:
        assert fake_keyring.get_password(config.KEYRING_SERVICE, name) is None


def test_the_key_of_an_own_postiz_is_not_old(client: TestClient) -> None:
    client.put("/api/settings", json={"publish": {"postiz_url": "https://postiz.example"}})
    client.put("/api/settings/secrets/postiz_api_key", json={"value": "own"})
    assert client.get("/api/settings").json()["old_keys"] == []


def test_a_creation_that_waited_for_a_yes_to_costs(trendknip_home: Path) -> None:
    paths.ensure_layout()
    assert free_only.SQL in schema.MIGRATIONS, "the step is registered"
    version = schema.MIGRATIONS.index(free_only.SQL)
    with sqlite3.connect(paths.db_path()) as db:
        for sql in schema.MIGRATIONS[:version]:
            db.executescript(sql)
        db.execute(f"PRAGMA user_version = {version}")
    plan = {"subject": "x", "count": 1, "seconds": 20, "language": "en"}
    options = {"pictures": ["ai_image"], "voice": {"kind": "computer", "id": "elevenlabs:abc"}}
    cost = {"currency": "USD", "amount": 1.2, "exact": False, "items": []}
    with sqlite3.connect(paths.db_path()) as db:
        db.execute(
            "INSERT INTO creations (id, prompt, plan_json, options_json, status, cost_json,"
            " allowed_json, created_at) VALUES ('c', 'p', ?, ?, 'asks', ?, ?, '2026-12-31')",
            (json.dumps(plan), json.dumps(options), json.dumps(cost), '{"ai_image": 7}'),
        )
        db.execute(
            "INSERT INTO creation_videos (id, creation_id, position, status)"
            " VALUES ('v', 'c', 0, 'working')"
        )
        db.execute(
            "INSERT INTO sources (id, type, path, created_at) VALUES ('s', 'upload', 'x', 'x')"
        )
        for number, (provider, status) in enumerate([("gemini", "failed"), ("anthropic", "done")]):
            db.execute(
                "INSERT INTO jobs (id, source_id, status, provider, created_at, updated_at)"
                " VALUES (?, 's', ?, ?, 'x', 'x')",
                (f"j{number}", status, provider),
            )
    database.init()
    creation = creation_store.get("c")
    assert creation is not None
    assert creation.status == "cancelled"
    assert creation.videos[0].status == "cancelled"
    assert creation.options.pictures == ["ai_image"], "what it was made with stays readable"
    with sqlite3.connect(paths.db_path()) as db:
        # A retry does not go to a service that is gone. What was done keeps its name.
        assert [r[0] for r in db.execute("SELECT provider FROM jobs ORDER BY id")] == [
            "quick",
            "anthropic",
        ]


def test_no_code_speaks_to_a_service_that_is_gone() -> None:
    places = [
        *(ROOT / "backend" / "trendknip").rglob("*.py"),
        *(ROOT / "frontend" / "src").rglob("*.ts*"),
        *(ROOT / "src-tauri" / "src").rglob("*.rs"),
        *(ROOT / "src-tauri" / "capabilities").glob("*.json"),
        ROOT / "src-tauri" / "tauri.conf.json",
    ]
    assert len(places) > 100
    found = [p.name for p in places if GONE_HOSTS.search(p.read_text(encoding="utf-8"))]
    assert found == []


def test_no_text_names_a_service_that_is_gone() -> None:
    names = re.compile(r"gemini|ai studio|openai|anthropic|claude|elevenlabs|postiz cloud", re.I)
    source = ROOT / "frontend" / "src"
    found = [
        path.name
        for path in source.rglob("*.ts*")
        # The list of old keys has to say what they were for.
        if ".test." not in path.name
        and path.name != "OldKeys.tsx"
        and names.search(path.read_text(encoding="utf-8"))
    ]
    assert found == []
