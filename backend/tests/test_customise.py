"""Themes and caption styles: rules, files, and routes."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config, paths
from trendknip.customise import styles, themes
from trendknip.customise.files import is_user_id
from trendknip.customise.styles import STYLE
from trendknip.customise.themes import BUILTIN_IDS, THEME
from trendknip.customise.validation import MAX_BYTES, InvalidFile, parse, validate

CASES = json.loads((Path(__file__).parent / "data/customise_cases.json").read_text("utf-8"))
ID = "user-0a1b2c3d"


def apply_change(base: dict[str, Any], case: dict[str, Any]) -> Any:
    changed = copy.deepcopy(base)
    if not case["path"]:
        return changed
    if case["path"] == ["*"]:
        return case["change"]["set"]
    *parents, last = case["path"]
    target = changed
    for key in parents:
        target = target[key]
    if case["change"].get("delete"):
        del target[last]
    else:
        target[last] = case["change"]["set"]
    return changed


def problems_of(value: Any, check: Any) -> list[list[str]]:
    try:
        validate(value, check)
    except InvalidFile as exc:
        return [[p["field"], p["code"]] for p in exc.problems]
    return []


@pytest.mark.parametrize(
    ("kind", "check", "case"),
    [("theme", THEME, case) for case in CASES["theme_cases"]]
    + [("style", STYLE, case) for case in CASES["style_cases"]],
    ids=lambda value: value["case"] if isinstance(value, dict) else "",
)
def test_shared_rules(kind: str, check: Any, case: dict[str, Any]) -> None:
    assert problems_of(apply_change(CASES[kind], case), check) == case["problems"]


@pytest.mark.parametrize(
    "content", [*CASES["not_json"], "[" * 60_000, '{"a": ' * 9_000, "\x00", "1" * 5000]
)
def test_broken_json_is_a_problem_not_a_crash(content: str) -> None:
    with pytest.raises(InvalidFile) as caught:
        parse(content.encode())
    assert caught.value.problems[0]["code"] == "not_json"


def test_huge_whole_number() -> None:
    theme = copy.deepcopy(CASES["theme"])
    theme["shape"]["radius"] = 10**400
    assert problems_of(theme, THEME) == [["shape.radius", "bad_number"]]


def test_problem_list_stays_short() -> None:
    with pytest.raises(InvalidFile) as caught:
        validate(CASES["theme"] | {f"{'x' * 500}{i}": i for i in range(1000)}, THEME)
    assert len(caught.value.problems) == 20
    assert all(len(p["field"]) <= 60 for p in caught.value.problems)


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


KINDS = {
    "themes": ("theme", ".trendknip-theme", "bad_theme"),
    "caption-styles": ("style", ".trendknip-style", "bad_style"),
}


@pytest.fixture(params=list(KINDS))
def route(request: pytest.FixtureRequest) -> str:
    return request.param


def item_for(route: str, **changes: Any) -> dict[str, Any]:
    return copy.deepcopy(CASES[KINDS[route][0]]) | {"id": ID} | changes


def stored(route: str) -> list[dict[str, Any]]:
    return (themes if route == "themes" else styles).all()


def error_code(response: Any, status: int) -> str:
    assert response.status_code == status, response.text
    return response.json()["detail"]["code"]


def test_save_change_and_delete(client: TestClient, route: str) -> None:
    item = item_for(route)
    assert client.put(f"/api/{route}/{ID}", json=item).json() == item
    client.put(f"/api/{route}/{ID}", json=item | {"name": " Anders "})
    assert [i["name"] for i in stored(route)] == ["Anders"]

    assert client.delete(f"/api/{route}/{ID}").status_code == 204
    assert stored(route) == []
    assert error_code(client.delete(f"/api/{route}/{ID}"), 404) == "not_found"


def test_export_delete_import_gives_the_same_item(
    client: TestClient, route: str, tmp_path: Path
) -> None:
    item = item_for(route, name="Één ☀️")
    client.put(f"/api/{route}/{ID}", json=item)
    file = tmp_path / f"shared{KINDS[route][1]}"
    assert client.post(f"/api/{route}/{ID}/export", json={"path": str(file)}).status_code == 204
    client.delete(f"/api/{route}/{ID}")

    response = client.post(f"/api/{route}/import", json={"path": str(file)})
    assert (response.status_code, response.json()) == (201, item)
    assert [p.name for p in tmp_path.glob(".trendknip-*")] == []


def test_import_never_replaces_an_item(client: TestClient, route: str, tmp_path: Path) -> None:
    file = tmp_path / f"shared{KINDS[route][1]}"
    # A byte order mark, as added by Notepad.
    file.write_text(json.dumps(item_for(route)), encoding="utf-8-sig")
    first, second = (
        client.post(f"/api/{route}/import", json={"path": str(file)}).json() for _ in range(2)
    )
    assert first["id"] == ID
    assert second["id"] != ID
    assert is_user_id(second["id"])
    assert second["name"] == f"{first['name']} 2"


def test_import_gives_a_built_in_id_a_new_one(client: TestClient, tmp_path: Path) -> None:
    file = tmp_path / "x.trendknip-theme"
    file.write_text(json.dumps(item_for("themes", id="montage")), encoding="utf-8")
    assert is_user_id(client.post("/api/themes/import", json={"path": str(file)}).json()["id"])


def test_import_explains_every_problem(client: TestClient, route: str, tmp_path: Path) -> None:
    _, suffix, code = KINDS[route]
    file = tmp_path / f"hostile{suffix}"
    file.write_text(json.dumps(item_for(route, css="*{display:none}", name="")), encoding="utf-8")
    response = client.post(f"/api/{route}/import", json={"path": str(file)})
    assert error_code(response, 422) == code
    assert [(p["field"], p["code"]) for p in response.json()["detail"]["problems"]] == [
        ("css", "unknown"),
        ("name", "bad_name"),
    ]
    assert stored(route) == []


def test_import_refuses_other_files(client: TestClient, route: str, tmp_path: Path) -> None:
    _, suffix, code = KINDS[route]
    paths.config_path().write_text("{}", encoding="utf-8")

    def attempt(path: Path | str) -> Any:
        return client.post(f"/api/{route}/import", json={"path": str(path)})

    assert error_code(attempt(paths.config_path()), 422) == "wrong_file_type"
    assert error_code(attempt(tmp_path / f"none{suffix}"), 404) == "file_missing"
    assert error_code(attempt(f"relative{suffix}"), 404) == "file_missing"
    folder = tmp_path / f"folder{suffix}"
    folder.mkdir()
    assert error_code(attempt(folder), 404) == "file_missing"

    large = tmp_path / f"large{suffix}"
    large.write_bytes(b" " * (MAX_BYTES + 1))
    response = attempt(large)
    assert error_code(response, 422) == code
    assert response.json()["detail"]["problems"][0]["code"] == "too_large"


def test_export_only_writes_its_own_kind_of_file(
    client: TestClient, route: str, tmp_path: Path
) -> None:
    client.put(f"/api/{route}/{ID}", json=item_for(route))
    url = f"/api/{route}/{ID}/export"
    victim = tmp_path / ".bashrc"
    victim.write_text("keep")
    assert error_code(client.post(url, json={"path": str(victim)}), 422) == "wrong_file_type"
    assert victim.read_text() == "keep"
    nowhere = tmp_path / "none" / f"x{KINDS[route][1]}"
    assert error_code(client.post(url, json={"path": str(nowhere)}), 422) == "cannot_write"
    missing = f"/api/{route}/user-ffffffff/export"
    assert error_code(client.post(missing, json={"path": str(nowhere)}), 404) == "not_found"


def test_save_refuses_a_bad_id_and_bad_content(client: TestClient, route: str) -> None:
    code = KINDS[route][2]
    for item_id in ("con", "x", "user-UPPERCASE", "user-short", "user-0a1b2c3d.."):
        response = client.put(f"/api/{route}/{item_id}", json=item_for(route, id=item_id))
        assert error_code(response, 422) == code
    other = client.put(f"/api/{route}/{ID}", json=item_for(route, id="user-ffffffff"))
    assert error_code(other, 422) == code
    assert error_code(client.put(f"/api/{route}/{ID}", content=b"NaN"), 422) == code
    surrogate = json.dumps(item_for(route) | {"\ud800": 1, "name": "\ud800"})
    assert error_code(client.put(f"/api/{route}/{ID}", content=surrogate), 422) == code
    assert stored(route) == []


def test_built_in_items_are_read_only(client: TestClient) -> None:
    for url in ("/api/themes/montage", "/api/caption-styles/bold_pop"):
        assert error_code(client.put(url, json={}), 409) == "builtin"
        assert error_code(client.delete(url), 409) == "builtin"


def test_style_ignores_read_only_fields(client: TestClient) -> None:
    sent = item_for("caption-styles") | {"builtin": False, "css_font_scale": 0.58}
    assert client.put(f"/api/caption-styles/{ID}", json=sent).json() == item_for("caption-styles")


def test_deleting_an_item_in_use_restores_the_default(client: TestClient) -> None:
    client.put(f"/api/themes/{ID}", json=item_for("themes"))
    client.put(f"/api/caption-styles/{ID}", json=item_for("caption-styles"))
    settings = config.load()
    settings.appearance.theme = settings.appearance.light_theme = ID
    settings.appearance.dark_theme = "high-contrast"
    settings.export.caption_style = ID
    config.save(settings)

    client.delete(f"/api/themes/{ID}")
    client.delete(f"/api/caption-styles/{ID}")
    after = config.load()
    assert after.appearance.model_dump() == {
        "follow_system": True,
        "theme": "montage",
        "light_theme": "daylight",
        "dark_theme": "high-contrast",
    }
    assert after.export.caption_style == "bold_pop"


def test_damaged_files_are_skipped(client: TestClient) -> None:
    client.put(f"/api/themes/{ID}", json=item_for("themes"))
    folder = paths.root() / "themes"
    (folder / "user-aaaaaaaa.json").write_text("{", encoding="utf-8")
    (folder / "notes.json").write_text("{}", encoding="utf-8")
    assert [theme["id"] for theme in client.get("/api/themes").json()] == [ID]


def test_built_in_ids_match_the_interface() -> None:
    source = Path(__file__).parents[2] / "frontend/src/themes/themes.ts"
    listed = re.findall(r"^    id: '([\w-]+)'", source.read_text("utf-8"), re.MULTILINE)
    assert set(listed) == BUILTIN_IDS == set(CASES["builtin_theme_ids"])
