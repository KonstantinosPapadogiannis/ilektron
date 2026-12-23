# ruff: noqa: RUF001 -- Greek test data, not look-alike Latin letters.
"""``/v1/enquiries`` against the compose Postgres and Redis (``make up``).

The clock is pinned through ``get_now``: the token's age, the rate-limit window and
``retention_until`` all come from it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.enquiries.router import RETENTION
from ilektron_api.main import create_app
from ilektron_api.ratelimit import ENQUIRY
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

ISSUED = datetime(2026, 12, 23, 10, 0, 5, tzinfo=UTC)
# A well-formed token this API never signed.
FORGED = ".".join((str(int(ISSUED.timestamp())), "0" * 32))


@dataclass
class FrozenClock:
    now: datetime


@pytest.fixture(scope="session")
async def migrated_db() -> Settings:
    settings = make_test_settings()
    try:
        await recreate_database(settings)
    except OSError as exc:
        pytest.skip(f"Postgres on :{settings.postgres_port} is not reachable ({exc}); make up")
    alembic(settings, "upgrade", "head")
    return settings


@pytest.fixture
async def engine(migrated_db: Settings) -> AsyncIterator[AsyncEngine]:
    eng = make_engine(migrated_db)
    async with driver_connection(eng) as conn:
        await conn.execute(f"TRUNCATE {', '.join(DATA_TABLES)} RESTART IDENTITY CASCADE")
    yield eng
    await eng.dispose()


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(ISSUED)


@pytest.fixture
async def app(
    migrated_db: Settings, engine: AsyncEngine, redis_db: str, clock: FrozenClock
) -> AsyncIterator[FastAPI]:
    settings = migrated_db.model_copy(update={"redis_url": redis_db})
    application = create_app(settings)
    application.dependency_overrides[get_now] = lambda: clock.now
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app, client=("198.51.100.7", 123))
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _token(client: AsyncClient, clock: FrozenClock) -> str:
    r = await client.get("/v1/enquiries/token")
    assert r.status_code == 200
    clock.now += timedelta(seconds=10)
    return str(r.json()["token"])


def _enquiry(token: str, **changes: Any) -> dict[str, Any]:
    body = {
        "name": "Μαρία Κ.",
        "company": "  ",
        "email": " ops@example.gr ",
        "phone": None,
        "fleet_size": "11-50",
        "message": "Θέλουμε demo για 30 οχήματα.",
        "locale": "el",
        "consent": True,
        "consent_version": "2026-12-23",
        "form_token": token,
        "website": "",
    }
    return body | changes


async def _rows(engine: AsyncEngine) -> list[Any]:
    async with driver_connection(engine) as conn:
        return list(await conn.fetch("SELECT * FROM contact_messages ORDER BY id"))


async def test_the_token_says_when_it_can_be_used(client: AsyncClient) -> None:
    r = await client.get("/v1/enquiries/token")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["not_before"] == "2026-12-23T10:00:08Z"
    assert body["expires_at"] == "2026-12-23T12:00:05Z"


async def test_an_enquiry_is_stored_with_its_consent_and_retention(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    r = await client.post("/v1/enquiries", json=_enquiry(await _token(client, clock)))
    assert r.status_code == 204
    assert r.content == b""
    [row] = await _rows(engine)
    assert row["name"] == "Μαρία Κ."
    assert row["email"] == "ops@example.gr"
    assert row["company"] is None
    assert row["fleet_size"] == "11-50"
    assert row["locale"] == "el"
    assert row["consent_version"] == "2026-12-23"
    assert row["received_at"] == clock.now
    assert row["retention_until"] == clock.now + RETENTION
    # Nothing about the request itself is kept.
    assert set(dict(row)) == {
        "id", "received_at", "name", "company", "email", "phone", "fleet_size",
        "message", "locale", "consent_version", "retention_until",
    }  # fmt: skip


async def test_a_filled_honeypot_gets_the_same_answer_and_stores_nothing(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    token = await _token(client, clock)
    r = await client.post("/v1/enquiries", json=_enquiry(token, website="https://spam.example"))
    assert r.status_code == 204
    assert await _rows(engine) == []


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"consent": False}, "consent_required"),
        ({"consent_version": "2025-01-01"}, "unknown_consent_version"),
        # The draft wording was never approved, so nobody may have agreed to it.
        ({"consent_version": "draft-2026-12-17"}, "unknown_consent_version"),
        ({"email": "ops@example"}, "invalid_email"),
        ({"email": "ops @example.gr"}, "invalid_email"),
        ({"form_token": FORGED}, "form_token_invalid"),
        ({"name": "Μ"}, "validation_failed"),
        ({"fleet_size": "5"}, "validation_failed"),
    ],
)
async def test_an_enquiry_without_what_it_needs_is_422_and_not_stored(
    client: AsyncClient,
    clock: FrozenClock,
    engine: AsyncEngine,
    changes: dict[str, Any],
    code: str,
) -> None:
    r = await client.post("/v1/enquiries", json=_enquiry(await _token(client, clock), **changes))
    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert r.json()["code"] == code
    assert await _rows(engine) == []


async def test_a_form_sent_the_moment_it_loads_is_told_to_wait(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    token = (await client.get("/v1/enquiries/token")).json()["token"]
    clock.now += timedelta(seconds=1)
    r = await client.post("/v1/enquiries", json=_enquiry(token))
    assert r.status_code == 422
    assert r.json()["code"] == "form_too_fast"
    assert r.headers["retry-after"] == "3"
    assert await _rows(engine) == []


async def test_an_expired_token_is_refused(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    token = await _token(client, clock)
    clock.now += timedelta(hours=2)
    r = await client.post("/v1/enquiries", json=_enquiry(token))
    assert r.json()["code"] == "form_token_invalid"
    assert await _rows(engine) == []


async def test_a_token_is_good_for_one_enquiry(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    token = await _token(client, clock)
    assert (await client.post("/v1/enquiries", json=_enquiry(token))).status_code == 204
    r = await client.post("/v1/enquiries", json=_enquiry(token))
    assert r.status_code == 422
    assert r.json()["code"] == "form_token_invalid"
    assert len(await _rows(engine)) == 1


async def test_a_token_is_spent_even_by_the_honeypot(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    token = await _token(client, clock)
    await client.post("/v1/enquiries", json=_enquiry(token, website="x"))
    r = await client.post("/v1/enquiries", json=_enquiry(token))
    assert r.json()["code"] == "form_token_invalid"
    assert await _rows(engine) == []


async def test_the_sixth_enquiry_in_an_hour_is_429(
    client: AsyncClient, clock: FrozenClock, engine: AsyncEngine
) -> None:
    for _ in range(ENQUIRY.limit):
        r = await client.post("/v1/enquiries", json=_enquiry(await _token(client, clock)))
        assert r.status_code == 204
    r = await client.post("/v1/enquiries", json=_enquiry(await _token(client, clock)))
    assert r.status_code == 429
    assert r.json()["code"] == "rate_limited"
    # 10:00:05 plus six tokens' 10 s: 10:01:05, so 3535 s are left in the hour.
    assert r.headers["retry-after"] == "3535"
    assert len(await _rows(engine)) == ENQUIRY.limit


async def test_without_redis_enquiries_are_still_taken(
    migrated_db: Settings, engine: AsyncEngine, clock: FrozenClock
) -> None:
    # Nothing listens on :1; the limiter and the token's spend fail open.
    settings = migrated_db.model_copy(update={"redis_url": "redis://127.0.0.1:1/0"})
    application = create_app(settings)
    application.dependency_overrides[get_now] = lambda: clock.now
    async with application.router.lifespan_context(application):
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            r = await c.post("/v1/enquiries", json=_enquiry(await _token(c, clock)))
    assert r.status_code == 204
    assert len(await _rows(engine)) == 1


async def test_no_redis_key_holds_the_address(client: AsyncClient, clock: FrozenClock) -> None:
    await client.post("/v1/enquiries", json=_enquiry(await _token(client, clock)))
    redis = Redis.from_url("redis://127.0.0.1:6389/15", decode_responses=True)
    try:
        keys = [key async for key in redis.scan_iter("*")]
    finally:
        await redis.aclose()
    assert keys
    assert not [key for key in keys if "198.51.100" in key]
