"""One shape for every error the interface has to explain."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException


def api_error(status: int, code: str, message: str, **extra: Any) -> HTTPException:
    """Build an error with a code the interface translates (docs/API.md)."""
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})
