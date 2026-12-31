"""Strict checks for theme and style files.

These files travel between users, so everything in them is untrusted: only known
fields with valid values get through. ``frontend/src/themes/validation.ts`` has
the same rules, and ``tests/data/customise_cases.json`` holds both to them.

A check takes a value and the name of its field. It returns the cleaned value and
adds what is wrong to ``problems``, so the user sees everything at once.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any, NoReturn

Problem = dict[str, Any]
Check = Callable[[Any, str, list[Problem]], Any]

MAX_BYTES = 64 * 1024
#: Enough to understand what is wrong, short enough to read.
MAX_PROBLEMS = 20
MAX_NAME = 60
MAX_FIELD = 60

_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
#: Control characters, marks that change the reading direction of the text around
#: them, and halves of characters that cannot be written to a file.
_UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff\ufeff]")


class InvalidFile(ValueError):
    """The content is not a valid theme or style."""

    def __init__(self, problems: list[Problem]) -> None:
        super().__init__(", ".join(f"{p['field']}: {p['code']}" for p in problems))
        self.problems = problems[:MAX_PROBLEMS]


def number(low: float, high: float, *, whole: bool = False) -> Check:
    def check(value: Any, field: str, problems: list[Problem]) -> Any:
        valid = (
            isinstance(value, int | float)
            and not isinstance(value, bool)
            and low <= value <= high
            and (not whole or value == int(value))
        )
        if not valid:
            problems.append({"field": field, "code": "bad_number", "min": low, "max": high})
            return None
        return int(value) if whole else value

    return check


def choice(*options: str) -> Check:
    def check(value: Any, field: str, problems: list[Problem]) -> Any:
        if not isinstance(value, str) or value not in options:
            problems.append({"field": field, "code": "bad_choice", "allowed": list(options)})
        return value

    return check


def color(value: Any, field: str, problems: list[Problem]) -> Any:
    if not isinstance(value, str) or not _COLOR.fullmatch(value):
        problems.append({"field": field, "code": "bad_color"})
        return None
    return value.upper()


def flag(value: Any, field: str, problems: list[Problem]) -> Any:
    if not isinstance(value, bool):
        problems.append({"field": field, "code": "bad_flag"})
    return value


def identifier(value: Any, field: str, problems: list[Problem]) -> Any:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        problems.append({"field": field, "code": "bad_id"})
    return value


def name(value: Any, field: str, problems: list[Problem]) -> Any:
    if (
        not isinstance(value, str)
        or _UNSAFE.search(value)
        or not 1 <= len(value.strip()) <= MAX_NAME
    ):
        problems.append({"field": field, "code": "bad_name", "max": MAX_NAME})
        return None
    return value.strip()


def nullable(check: Check) -> Check:
    return lambda value, field, problems: None if value is None else check(value, field, problems)


def record(fields: dict[str, Check]) -> Check:
    """An object with exactly these fields."""

    def check(value: Any, field: str, problems: list[Problem]) -> Any:
        if not isinstance(value, dict):
            problems.append({"field": field, "code": "not_an_object"})
            return None
        prefix = f"{field}." if field else ""
        for key in value:
            if key not in fields:
                shown = _UNSAFE.sub("?", key)[:MAX_FIELD]
                problems.append({"field": f"{prefix}{shown}", "code": "unknown"})
        cleaned = {}
        for key, check_field in fields.items():
            if key in value:
                cleaned[key] = check_field(value[key], f"{prefix}{key}", problems)
            else:
                problems.append({"field": f"{prefix}{key}", "code": "missing"})
        return cleaned

    return check


def _reject_constant(constant: str) -> NoReturn:
    raise ValueError(f"{constant} is not valid JSON")


def validate(value: Any, check: Check) -> dict[str, Any]:
    problems: list[Problem] = []
    cleaned: dict[str, Any] = check(value, "", problems)
    if problems:
        raise InvalidFile(problems)
    return cleaned


def parse(content: bytes) -> Any:
    if len(content) > MAX_BYTES:
        raise InvalidFile([{"field": "", "code": "too_large", "max_kb": MAX_BYTES // 1024}])
    try:
        # NaN and Infinity are Python extensions that no other JSON reader accepts.
        return json.loads(content.decode("utf-8-sig"), parse_constant=_reject_constant)
    except (ValueError, RecursionError) as exc:
        raise InvalidFile([{"field": "", "code": "not_json"}]) from exc
