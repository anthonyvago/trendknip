"""FastAPI application factory.

Based on ``app.py`` from artbyjazi/autoclip (MIT), see THIRD_PARTY_NOTICES.md.

The original served the web frontend as well. Here the frontend ships inside the
Tauri shell, so this process only offers the API.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__, activity, db, paths, recordings
from .api import api_router
from .api.errors import InternalErrorMiddleware, add_error_handlers
from .cleanup import remove_leftovers
from .create import readings
from .create.inspiration import reader as inspirations
from .create.maker import maker
from .create.voices.fetching import fetcher
from .db import feed_store, look_store
from .discover import planning
from .discover.service import feed_service
from .generate.service import generator
from .importers import refusals
from .importers.youtube_ytdlp import remove_partial_downloads
from .jobs.events import broker
from .jobs.exports import exports
from .jobs.previews import previews
from .jobs.queue import queue
from .pipeline import framing_turns
from .retention import clean_up
from .security import TOKEN_HEADER, Security, SecurityMiddleware

log = logging.getLogger(__name__)

#: Set to "1" to serve the API without starting the background job worker.
ENV_NO_WORKER = "TRENDKNIP_NO_WORKER"


#: In the background the app can run for weeks.
CLEAN_UP_EVERY_S = 24 * 3600


async def _clean_up_daily() -> None:
    while True:
        await asyncio.sleep(CLEAN_UP_EVERY_S)
        try:
            await asyncio.to_thread(clean_up)
            await asyncio.to_thread(inspirations.clean_up)
        except Exception:
            log.exception("The daily clean-up failed.")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    paths.ensure_layout()
    db.init()
    # Before the first answer, so data that expired while the app was closed is never shown.
    feed_store.cleanup(planning.now_utc())
    refusals.load()
    broker.bind_loop(asyncio.get_running_loop())
    framing_turns.turns.open()
    exports.start()
    previews.start()
    recordings.start()
    # Emptying the log comes last: it also covers what a crash or a busy moment left.
    for step in (
        remove_leftovers,
        remove_partial_downloads,
        recordings.remove_unused,
        readings.remove_old,
        look_store.interrupted_inspirations,
        inspirations.clean_up,
        clean_up,
        db.empty_log,
    ):
        try:
            step()
        except Exception:  # Tidying up must never keep the app from starting.
            log.exception("%s failed at start-up.", step.__name__)

    # Running without a worker makes API tests deterministic: jobs stay queued
    # instead of racing off.
    if os.environ.get(ENV_NO_WORKER) != "1":
        feed_service.start()
        generator.start()
        if app.state.start_jobs:
            await queue.start()
            await asyncio.to_thread(maker.start)
            readings.readings.start()
            fetcher.start()

    daily = asyncio.create_task(_clean_up_daily())
    log.info("TrendKnip backend %s ready.", __version__)
    try:
        yield
    finally:
        daily.cancel()
        await feed_service.stop()
        await inspirations.stop()
        recordings.stop()
        await asyncio.to_thread(generator.stop)
        framing_turns.turns.close()
        await asyncio.to_thread(fetcher.stop)
        await asyncio.to_thread(readings.readings.stop)
        await asyncio.to_thread(maker.stop)
        await asyncio.to_thread(exports.stop)
        await asyncio.to_thread(previews.stop)
        await queue.stop()
        # The process ends without closing its connections, so SQLite would leave the log.
        await asyncio.to_thread(db.empty_log)


def create_app(security: Security, *, start_jobs: bool = True) -> FastAPI:
    """Build the app. Without ``start_jobs`` the caller starts the job queue itself."""
    app = FastAPI(
        title="TrendKnip",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.security = security
    app.state.start_jobs = start_jobs
    add_error_handlers(app)
    # Added last runs first. CORS answers preflight requests, which by design carry no
    # token, and then every real request passes the security checks. Closest to the
    # routes is the one that catches their errors, so its answer passes CORS too.
    app.add_middleware(InternalErrorMiddleware)
    app.add_middleware(SecurityMiddleware, security=security)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(security.origins),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[TOKEN_HEADER, "Content-Type"],
        max_age=600,
    )
    app.include_router(api_router)

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        work = await asyncio.to_thread(activity.current)
        return {"status": "ok", "version": __version__, "busy": bool(work), "work": work}

    return app
