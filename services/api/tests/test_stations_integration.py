"""The stations router against the real schema (``make up``, Postgres on :5442).

Seeds minimal rows directly (one operator, one location, two EVSEs) rather than
through the OCPI swap pipeline -- that pipeline has its own contract tests; this one
is about what the API does with rows that are already there.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.main import create_app
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC)
FRESH = NOW - timedelta(minutes=5)
STALE = NOW - timedelta(hours=3)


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


async def _seed_station(
    engine: AsyncEngine,
    *,
    location_id: str,
    operator_last_change_at: datetime | None,
    evse_status: str = "AVAILABLE",
) -> None:
    async with driver_connection(engine) as conn:
        # One operator per seeded station: each test controls staleness per station.
        operator_id = await conn.fetchval(
            """
            INSERT INTO operators (country_code, party_id, name_raw)
            VALUES ('GR', 'PPC', $1) RETURNING id
            """,
            f"Test operator for {location_id}",
        )
        await conn.execute(
            """
            INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)
            VALUES ($1, $2, $3)
            """,
            operator_id,
            operator_last_change_at,
            NOW,
        )
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city,
                postal_code, country, geom, publish, is_test, last_updated
            ) VALUES (
                $1, 'GR', 'PPC', $2, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $3
            )
            """,
            location_id,
            operator_id,
            FRESH,
        )
        evse_id = await conn.fetchval(
            """
            INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated)
            VALUES ($1, 'EVSE1', $2, $3, $3) RETURNING id
            """,
            location_id,
            evse_status,
            FRESH,
        )
        await conn.execute(
            """
            INSERT INTO connectors (
                evse_id, ocpi_id, standard, format, power_type, max_voltage, max_amperage, kw,
                last_updated
            ) VALUES ($1, '1', 'IEC_62196_T2_COMBO', 'SOCKET', 'DC', 500, 300, 150.0, $2)
            """,
            evse_id,
            FRESH,
        )


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    settings = Settings(env="test", postgres_db=engine.url.database, _env_file=None)  # type: ignore[call-arg]
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


async def test_fresh_station_shows_real_status(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-TEST-1", operator_last_change_at=FRESH)
    r = await client.get("/v1/stations/GR-TEST-1")
    assert r.status_code == 200
    body = r.json()
    assert body["evses"][0]["effective_status"] == "AVAILABLE"
    assert body["evses"][0]["stale"] is False


async def test_stale_operator_masks_status_as_unknown(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-TEST-2", operator_last_change_at=STALE)
    r = await client.get("/v1/stations/GR-TEST-2")
    assert r.status_code == 200
    body = r.json()
    assert body["evses"][0]["status"] == "AVAILABLE"
    assert body["evses"][0]["effective_status"] == "UNKNOWN"
    assert body["evses"][0]["stale"] is True


async def test_unknown_station_is_404_problem_json(client: AsyncClient) -> None:
    r = await client.get("/v1/stations/does-not-exist")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


async def test_available_filter_excludes_stale_operators(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-FRESH", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-STALE", operator_last_change_at=STALE)
    r = await client.get("/v1/stations", params={"status": "available"})
    assert r.status_code == 200
    ids = [item["id"] for item in r.json()["items"]]
    assert ids == ["GR-FRESH"]


async def test_list_paginates_with_cursor(engine: AsyncEngine, client: AsyncClient) -> None:
    for i in range(3):
        await _seed_station(engine, location_id=f"GR-PAGE-{i}", operator_last_change_at=FRESH)
    first = await client.get("/v1/stations", params={"limit": 2})
    assert first.status_code == 200
    first_body = first.json()
    assert len(first_body["items"]) == 2
    assert first_body["next_cursor"] is not None

    second = await client.get(
        "/v1/stations", params={"limit": 2, "cursor": first_body["next_cursor"]}
    )
    assert second.status_code == 200
    second_body = second.json()
    assert len(second_body["items"]) == 1
    assert second_body["next_cursor"] is None

    first_ids = {item["id"] for item in first_body["items"]}
    second_ids = {item["id"] for item in second_body["items"]}
    assert first_ids.isdisjoint(second_ids)
