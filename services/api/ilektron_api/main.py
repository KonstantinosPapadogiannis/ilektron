from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_client import make_asgi_app
from redis.asyncio import Redis

from ilektron_api.cost.router import router as cost_router
from ilektron_api.errors import install_error_handlers
from ilektron_api.health import router as health_router
from ilektron_api.meta.router import router as meta_router
from ilektron_api.networks.router import router as networks_router
from ilektron_api.search.router import router as search_router
from ilektron_api.stations.router import router as stations_router
from ilektron_common.logging import configure_logging
from ilektron_common.settings import Settings, get_settings
from ilektron_db.session import make_engine, make_sessionmaker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.secret_values())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = make_engine(settings)
        app.state.sessionmaker = make_sessionmaker(app.state.engine)
        app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            yield
        finally:
            await app.state.redis.aclose()
            await app.state.engine.dispose()

    # Caddy serves this app under /api and strips the prefix; uvicorn runs with
    # --root-path /api so OpenAPI server URLs stay right. /metrics is blocked at Caddy.
    app = FastAPI(
        title="Ilektron API",
        version="0.1.0",
        openapi_url="/v1/openapi.json",
        docs_url="/v1/docs" if settings.env != "demo" else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(stations_router)
    app.include_router(cost_router)
    app.include_router(networks_router)
    app.include_router(search_router)
    app.include_router(meta_router)
    app.mount("/metrics", make_asgi_app())
    return app


app = create_app()
