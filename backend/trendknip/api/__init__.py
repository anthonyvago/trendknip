"""REST API routers."""

from __future__ import annotations

from fastapi import APIRouter

from . import ai, clips, exports, jobs, media, models, publish, settings, sources, storage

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
api_router.include_router(publish.router)
