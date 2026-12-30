"""One shape for every error the interface has to explain."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from ..discover.planning import TooManyTopicsError


def api_error(status: int, code: str, message: str, **extra: Any) -> HTTPException:
    """Build an error with a code the interface translates (docs/API.md)."""
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def too_many_topics(error: TooManyTopicsError) -> HTTPException:
    return api_error(
        422,
        "too_many_topics",
        str(error),
        max=error.max_topics,
        suggested_interval=error.suggested_interval,
    )
