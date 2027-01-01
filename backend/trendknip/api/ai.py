"""AI providers: which are usable, which models they offer, and Ollama downloads."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from .. import config
from ..providers import PROVIDER_NAMES, ProviderError, build_provider
from .errors import api_error

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["ai"])

DetailCode = Literal[
    "ok",
    "no_key",
    "bad_key",
    "unreachable",
    "no_models",
    "rate_limited",
    "error",
    "not_ollama",
    "http_only",
]

_DETAIL_CODES: dict[str, DetailCode] = {
    "ai_no_key": "no_key",
    "ai_bad_key": "bad_key",
    "ai_unreachable": "unreachable",
    "ai_ollama_unreachable": "unreachable",
    "ai_not_ollama": "not_ollama",
    "ai_ollama_http": "http_only",
    "ai_rate_limited": "rate_limited",
}


class ModelChoiceOut(BaseModel):
    id: str
    name: str


class ProviderOut(BaseModel):
    name: str
    requires_key: bool
    has_key: bool
    available: bool
    detail_code: DetailCode
    models: list[ModelChoiceOut]


class PullIn(BaseModel):
    model: str = Field(max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")


async def _status(name: str, settings: config.Settings) -> ProviderOut:
    # In a thread: this loads the SDK and reads the keyring.
    provider = await asyncio.to_thread(build_provider, name, settings)
    models: list[ModelChoiceOut] = []
    detail: DetailCode
    try:
        for model in await provider.list_models():
            models.append(ModelChoiceOut(id=model.id, name=model.name))
        detail = "ok" if models else "no_models"
    except ProviderError as exc:
        detail = _DETAIL_CODES.get(exc.code, "error")
    except Exception as exc:  # one odd service must not hide the others
        log.warning("Could not list the models of %s (%s).", name, type(exc).__name__)
        models, detail = [], "error"
    return ProviderOut(
        name=name,
        requires_key=provider.requires_key,
        has_key=provider.api_key is not None,
        available=detail == "ok",
        detail_code=detail,
        models=models,
    )


@router.get("/providers")
async def providers() -> list[ProviderOut]:
    """Ask every provider with a key for its models. That does not use up a free limit."""
    settings = await asyncio.to_thread(config.load)
    return list(await asyncio.gather(*(_status(name, settings) for name in PROVIDER_NAMES)))


@router.get("/providers/{name}")
async def one_provider(name: str) -> ProviderOut:
    """Only the chosen one, to check it right before an analysis."""
    if name not in PROVIDER_NAMES:
        raise api_error(404, "not_found", "There is no such AI provider.")
    return await _status(name, await asyncio.to_thread(config.load))


@router.post("/ollama/pull")
async def pull_ollama_model(payload: PullIn) -> EventSourceResponse:
    """Let Ollama download a model. Closing the connection stops the download."""
    from ..providers.ollama_provider import OllamaProvider, is_cloud_model

    if is_cloud_model(payload.model):
        raise api_error(422, "cloud_model", "This Ollama model runs in the cloud.")

    settings = await asyncio.to_thread(config.load)
    provider = OllamaProvider(payload.model, base_url=settings.provider("ollama").base_url)

    async def stream() -> AsyncIterator[dict[str, Any]]:
        try:
            async for update in provider.pull(payload.model):
                yield {"event": "progress", "data": json.dumps(update)}
        except ProviderError as exc:
            yield {"event": "failed", "data": json.dumps({"error_code": exc.code})}
        else:
            yield {"event": "done", "data": "{}"}

    return EventSourceResponse(stream())
