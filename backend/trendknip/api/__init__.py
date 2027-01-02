"""REST API routers."""

from __future__ import annotations

from fastapi import APIRouter

from . import (
    ai,
    branding,
    clips,
    create,
    create_voices,
    customise,
    discover,
    exports,
    footage,
    generate,
    jobs,
    links,
    look,
    media,
    models,
    publish,
    reports,
    results,
    rights,
    settings,
    sources,
    storage,
    updates,
    voice,
)

__all__ = ["api_router"]

api_router = APIRouter()
api_router.include_router(sources.router)
api_router.include_router(jobs.router)
api_router.include_router(clips.router)
api_router.include_router(exports.router)
api_router.include_router(media.router)
api_router.include_router(storage.router)
api_router.include_router(settings.router)
api_router.include_router(ai.router)
api_router.include_router(models.router)
api_router.include_router(rights.router)
api_router.include_router(links.router)
api_router.include_router(look.router)
api_router.include_router(updates.router)
api_router.include_router(discover.router)
api_router.include_router(publish.router)
api_router.include_router(customise.router)
api_router.include_router(reports.router)
api_router.include_router(branding.router)
api_router.include_router(results.router)
api_router.include_router(voice.router)
api_router.include_router(footage.router)
# Before create.router, where "voices" would be the id of a creation.
api_router.include_router(create_voices.router)
api_router.include_router(create_voices.media)
api_router.include_router(create.router)
api_router.include_router(generate.router)
