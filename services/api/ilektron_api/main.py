from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from fastapi import Depends, FastAPI
from prometheus_client import make_asgi_app
from redis.asyncio import Redis

from ilektron_api.cost.router import router as cost_router
from ilektron_api.enquiries.form_token import token_key
from ilektron_api.enquiries.router import router as enquiries_router
from ilektron_api.enquiries.router import token_router as enquiry_token_router
from ilektron_api.errors import install_error_handlers
from ilektron_api.handover.plan import router as plan_router
from ilektron_api.handover.router import router as handover_router
from ilektron_api.health import router as health_router
from ilektron_api.itineraries.config import load_fit_config
from ilektron_api.itineraries.router import router as fit_router
from ilektron_api.meta.router import router as meta_router
from ilektron_api.networks.router import router as networks_router
from ilektron_api.ranking.config import load_ranking_config
from ilektron_api.ranking.roads import OsrmRouter
from ilektron_api.ranking.router import router as rank_router
from ilektron_api.ratelimit import COMPUTE, ENQUIRY, READ, RateLimit, hmac_key
from ilektron_api.search.router import router as search_router
from ilektron_api.stations.router import router as stations_router
from ilektron_api.status.router import router as status_router
from ilektron_api.vehicles.router import router as vehicles_router
from ilektron_api.weather.cache import RedisStore, WeatherCache
from ilektron_api.weather.client import MetClient
from ilektron_api.weather.config import load_weather_config
from ilektron_api.weather.service import Forecasts, NoForecasts, WeatherService
from ilektron_common.logging import configure_logging
from ilektron_common.settings import Settings, get_settings
from ilektron_db.session import make_engine, make_sessionmaker

# redis-py's from_url waits up to 5 s to connect and 5 s for each reply. Redis runs next
# to the API and answers in well under a millisecond, so a quarter of a second without an
# answer means it is down; the rate limits and the summary cache then do without it
# instead of holding the request back.
REDIS_TIMEOUT_S = 0.25


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.secret_values())
    # httpx logs each request's URL at INFO, and the road tables' URLs carry the driver's
    # origin, a personal datum (brief/legal.md): only its warnings are kept.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Read before anything is opened: the ranking cannot run without its assumptions,
        # so a missing or malformed file stops the API at start-up, not at a request.
        app.state.ranking_config = load_ranking_config(settings.config_dir / "ranking.yaml")
        app.state.fit_config = load_fit_config(settings.config_dir / "fit.yaml")
        weather_config = load_weather_config(settings.config_dir / "weather.yaml")
        app.state.engine = make_engine(settings)
        app.state.sessionmaker = make_sessionmaker(app.state.engine)
        app.state.redis = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=REDIS_TIMEOUT_S,
            socket_timeout=REDIS_TIMEOUT_S,
        )
        app.state.ratelimit_key = hmac_key(settings)
        app.state.form_token_key = token_key(app.state.ratelimit_key)
        # No proxy from the environment: the road tables' URLs carry the driver's origin,
        # and they go to OSRM alone.
        app.state.osrm_client = httpx.AsyncClient(trust_env=False)
        app.state.road_router = OsrmRouter(app.state.osrm_client, settings.osrm_url)
        # The weather (M19, ADR 0029). Tests never reach MET: env "test" has no forecasts.
        app.state.met_client = httpx.AsyncClient(trust_env=False)
        forecasts: Forecasts = NoForecasts()
        if settings.env != "test":
            met = MetClient(
                app.state.met_client,
                weather_config.source.endpoint,
                timeout_s=weather_config.timeout_s,
            )
            forecasts = WeatherCache(
                RedisStore(app.state.redis),
                met,
                min_interval=timedelta(hours=weather_config.min_interval_hours),
            )
        app.state.weather = WeatherService(forecasts, weather_config)
        try:
            yield
        finally:
            await app.state.osrm_client.aclose()
            await app.state.met_client.aclose()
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
    # Probes and /metrics stay unlimited; every public /v1 route has exactly one policy.
    read, compute = [Depends(RateLimit(READ))], [Depends(RateLimit(COMPUTE))]
    enquiry = [Depends(RateLimit(ENQUIRY))]
    app.include_router(health_router)
    app.include_router(stations_router, dependencies=read)
    app.include_router(status_router, dependencies=read)
    app.include_router(cost_router, dependencies=compute)
    app.include_router(rank_router, dependencies=compute)
    app.include_router(networks_router, dependencies=read)
    app.include_router(search_router, dependencies=read)
    app.include_router(meta_router, dependencies=read)
    app.include_router(vehicles_router, dependencies=read)
    app.include_router(handover_router, dependencies=read)
    app.include_router(plan_router, dependencies=compute)
    app.include_router(fit_router, dependencies=compute)
    app.include_router(enquiry_token_router, dependencies=read)
    app.include_router(enquiries_router, dependencies=enquiry)
    app.mount("/metrics", make_asgi_app())
    return app


app = create_app()
