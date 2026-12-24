"""Rate limits (ADR 0015) against the compose Redis (``make up``, :6389, db 15).

``/v1/sources`` reads no table, so these tests need Redis only; the clock is pinned
through ``get_now`` because the window a request counts in comes from it.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from ilektron_api.clock import get_now
from ilektron_api.main import create_app
from ilektron_api.ratelimit import READ
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings

pytestmark = pytest.mark.integration

# 45 s into a minute, so a refused request is told to come back in 15 s.
MINUTE = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)

# The public surface and the policy each operation counts against. A new /v1 route
# fails test_every_public_operation_is_limited until it is given one here and in main.py.
POLICY_OF = {
    "GET /v1/stations": "read",
    "GET /v1/stations/summary": "read",
    "GET /v1/stations/geo": "read",
    "POST /v1/stations/rank": "compute",
    "GET /v1/stations/{station_id}": "read",
    "GET /v1/stations/{station_id}/tariffs": "read",
    "GET /v1/stations/{station_id}/history": "read",
    "GET /v1/status": "read",
    "POST /v1/cost/estimate": "compute",
    "GET /v1/networks": "read",
    "GET /v1/networks/{slug}": "read",
    "GET /v1/search": "read",
    "GET /v1/vehicles": "read",
    "GET /v1/vehicles/{vehicle_id}": "read",
    "GET /v1/handover/points": "read",
    "GET /v1/handover/points/{point_id}": "read",
    "POST /v1/handover/plan": "compute",
    "POST /v1/itineraries/fit": "compute",
    "GET /v1/sync/status": "read",
    "GET /v1/sources": "read",
    "GET /v1/meta": "read",
    "GET /v1/enquiries/token": "read",
    "POST /v1/enquiries": "enquiry",
}


@dataclass
class FrozenClock:
    now: datetime


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(MINUTE + timedelta(seconds=45))


@asynccontextmanager
async def _running_app(
    redis_url: str, clock: FrozenClock, **settings: Any
) -> AsyncIterator[FastAPI]:
    app = create_app(Settings(env="test", redis_url=redis_url, _env_file=None, **settings))  # type: ignore[call-arg]
    app.dependency_overrides[get_now] = lambda: clock.now
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def app(redis_db: str, clock: FrozenClock) -> AsyncIterator[FastAPI]:
    async with _running_app(redis_db, clock) as running:
        yield running


def _client(app: FastAPI, host: str = "127.0.0.1") -> AsyncClient:
    transport = ASGITransport(app=app, client=(host, 123))
    return AsyncClient(transport=transport, base_url="http://test")


async def _use_up_reads(client: AsyncClient) -> None:
    for _ in range(READ.limit):
        r = await client.get("/v1/sources")
        assert r.status_code == 200


async def test_the_request_over_the_read_limit_is_429_problem_json(app: FastAPI) -> None:
    async with _client(app) as c:
        await _use_up_reads(c)
        r = await c.get("/v1/sources")
    assert r.status_code == 429
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert r.headers["retry-after"] == "15"
    body = r.json()
    assert body["code"] == "rate_limited"
    assert body["status"] == 429
    assert body["instance"] == "/v1/sources"


async def test_the_count_starts_again_in_the_next_minute(app: FastAPI, clock: FrozenClock) -> None:
    async with _client(app) as c:
        await _use_up_reads(c)
        assert (await c.get("/v1/sources")).status_code == 429
        clock.now = MINUTE + timedelta(seconds=60)
        r = await c.get("/v1/sources")
    assert r.status_code == 200


async def test_each_client_address_counts_separately(app: FastAPI) -> None:
    async with _client(app) as c:
        await _use_up_reads(c)
        assert (await c.get("/v1/sources")).status_code == 429
    async with _client(app, host="203.0.113.5") as other:
        r = await other.get("/v1/sources")
    assert r.status_code == 200


async def test_reads_do_not_use_up_the_compute_limit(app: FastAPI) -> None:
    async with _client(app) as c:
        await _use_up_reads(c)
        assert (await c.get("/v1/sources")).status_code == 429
        # An empty body is refused by validation, after the limiter has let it through.
        r = await c.post("/v1/cost/estimate", json={})
    assert r.status_code == 422


async def test_processes_with_the_configured_key_share_one_count(
    redis_db: str, clock: FrozenClock
) -> None:
    key = SecretStr("a shared rate-limit key for the test")
    async with (
        _running_app(redis_db, clock, ratelimit_key=key) as first,
        _running_app(redis_db, clock, ratelimit_key=key) as second,
    ):
        async with _client(first) as c:
            await _use_up_reads(c)
        async with _client(second) as c:
            r = await c.get("/v1/sources")
    assert r.status_code == 429


async def test_every_public_operation_is_limited(app: FastAPI) -> None:
    """Every /v1 operation in the OpenAPI document counts against its policy. With the
    client's counters already past every limit, each is refused before its handler
    runs, so this needs no database."""
    redis = app.state.redis
    seen = {}
    async with _client(app) as c:
        # A request under each policy creates the client's counters for this window...
        assert (await c.get("/v1/sources")).status_code == 200
        assert (await c.post("/v1/cost/estimate", json={})).status_code == 422
        assert (await c.post("/v1/enquiries", json={})).status_code == 422
        counters = sorted([key async for key in redis.scan_iter("rl:*")])
        assert len(counters) == 3
        # ...which are then pushed past every limit (INCRBY keeps their TTL).
        for key in counters:
            await redis.incrby(key, 1_000_000)
        for path, operations in app.openapi()["paths"].items():
            if not path.startswith("/v1/"):
                continue
            for method in operations:
                before = await redis.mget(counters)
                r = await c.request(method, re.sub(r"\{\w+\}", "1", path))
                after = await redis.mget(counters)
                counted = [
                    key.split(":")[1]  # rl:{policy}:{client}:{window}
                    for key, old, new in zip(counters, before, after, strict=True)
                    if new != old
                ]
                seen[f"{method.upper()} {path}"] = (r.status_code, counted)
    assert seen == {operation: (429, [policy]) for operation, policy in POLICY_OF.items()}
