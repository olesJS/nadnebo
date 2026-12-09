from fastapi import APIRouter, FastAPI

from app.api.v1 import auth, health
from app.config import get_settings
from app.core.errors import register_error_handlers
from app.core.rate_limit import RateLimiter

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, openapi_url=f"{API_PREFIX}/openapi.json")
    register_error_handlers(app)
    # SPEC §8: at most 5 login attempts per minute per IP.
    app.state.login_limiter = RateLimiter(limit=5, window_seconds=60)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health.router)
    api.include_router(auth.router)
    app.include_router(api)
    return app


app = create_app()
