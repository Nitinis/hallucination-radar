"""App factory.  Run:  uvicorn app.main:create_app --factory"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import consent, health, keys, reports
from .config import Settings
from .db import make_engine, make_session_factory
from .errors import install_error_handlers
from .middleware import BodySizeLimitMiddleware
from .services.ratelimit import RateLimiter


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_):
        yield
        engine.dispose()

    app = FastAPI(
        lifespan=lifespan,
        title="Hallucination Radar API", version="0.1.0",
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.limiters = {
        "preview": RateLimiter(settings.preview_rate_per_min),
        "submit": RateLimiter(settings.submit_rate_per_min),
    }
    install_error_handlers(app)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_body_bytes)
    if settings.cors_origins:  # off by default; added last so it is the outermost layer
        app.add_middleware(
            CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
            allow_methods=["GET", "POST", "DELETE"], allow_headers=["Authorization", "Content-Type"],
            expose_headers=["Retry-After"], max_age=600,
        )
    app.include_router(health.router)
    app.include_router(consent.router)
    app.include_router(reports.router)
    app.include_router(keys.router)
    logging.getLogger("halradar").addHandler(logging.NullHandler())
    return app
