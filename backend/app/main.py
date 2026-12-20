import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.api.v1 import (
    admin,
    auth,
    catalog,
    clubs,
    events,
    gear,
    health,
    locations,
    meta,
    moderation,
    night,
    notifications,
    observations,
    passes,
    reports,
    sky,
)
from app.config import get_settings
from app.core.errors import register_error_handlers
from app.core.nul_guard import RejectNulMiddleware
from app.core.rate_limit import RateLimiter
from app.db import SessionLocal
from app.scheduler import create_scheduler, sync_jobs

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Start the in-process scheduler (the backend runs as exactly one process)."""
    if not get_settings().scheduler_enabled:
        yield
        return
    scheduler = create_scheduler()
    # Start first: only a running scheduler enforces unique job ids (replace_existing).
    scheduler.start()
    app.state.scheduler = scheduler
    try:
        with SessionLocal() as db:
            sync_jobs(scheduler, db)
    except Exception:
        logging.getLogger(__name__).exception("could not schedule imports")
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name, openapi_url=f"{API_PREFIX}/openapi.json", lifespan=lifespan
    )
    register_error_handlers(app)
    # PostgreSQL text cannot hold NUL: reject it in any request text with 422, not 500.
    app.add_middleware(RejectNulMiddleware)
    # SPEC §8: at most 5 login attempts per minute per IP.
    app.state.login_limiter = RateLimiter(limit=5, window_seconds=60)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health.router)
    api.include_router(auth.router)
    api.include_router(catalog.router)
    api.include_router(locations.router)
    api.include_router(passes.router)
    api.include_router(sky.router)
    api.include_router(meta.router)
    api.include_router(night.router)
    api.include_router(clubs.router)
    api.include_router(events.club_events)
    api.include_router(events.router)
    api.include_router(gear.club_gear)
    api.include_router(gear.router)
    api.include_router(observations.router)
    api.include_router(moderation.router)
    api.include_router(notifications.router)
    api.include_router(admin.router)
    api.include_router(reports.router)
    app.include_router(api)
    return app


app = create_app()
