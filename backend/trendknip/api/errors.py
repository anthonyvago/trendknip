"""One shape for every error the interface has to explain."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..discover.planning import TooManyTopicsError
from ..errors import Space

log = logging.getLogger(__name__)


def api_error(status: int, code: str, message: str, **extra: Any) -> HTTPException:
    """Build an error with a code the interface translates (docs/API.md)."""
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def disk_full(space: Space | None, code: str = "disk_full") -> HTTPException:
    """The numbers belong with it, so the user knows how much to free up."""
    numbers = asdict(space) if space else {}
    return api_error(507, code, "There is not enough free disk space.", **numbers)


def too_many_topics(error: TooManyTopicsError) -> HTTPException:
    return api_error(
        422,
        "too_many_topics",
        str(error),
        max=error.max_topics,
        suggested_interval=error.suggested_interval,
    )


def add_error_handlers(app: FastAPI) -> None:
    """Give the errors of the framework itself the same shape."""
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)


def _response(status: int, detail: dict[str, Any], **options: Any) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail}, **options)


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    detail: Any = exc.detail
    if not isinstance(detail, dict):
        code = "not_found" if exc.status_code == 404 else "invalid_request"
        detail = {"code": code, "message": str(detail)}
    return _response(exc.status_code, detail, headers=exc.headers)


async def _invalid_request(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Only the places: the values can be a title or a key.
    fields = [".".join(str(part) for part in error["loc"][1:]) for error in exc.errors()]
    message = "The request does not have the expected form."
    return _response(422, {"code": "invalid_request", "message": message, "fields": fields})


class InternalErrorMiddleware:
    """Answer an unexpected exception with an error the interface can read.

    Starlette's own handler sits outside every middleware, so its answer has no CORS
    headers. The webview then hides it, and the app seems to have lost its backend.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def watch(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except Exception:
            if started:
                raise  # half an answer cannot be taken back
            log.exception("Unexpected error in %s %s.", scope["method"], scope["path"])
            response = _response(500, {"code": "internal", "message": "Unexpected error."})
            await response(scope, receive, send)
