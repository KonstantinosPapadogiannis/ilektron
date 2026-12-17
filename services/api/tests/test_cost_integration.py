"""``POST /api/v1/cost/estimate`` against the real schema (``make up``, Postgres on :5442)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.main import create_app
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC)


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


async def _seed_connector_with_tariff(engine: AsyncEngine, *, elements: list[dict]) -> int:
    async with driver_connection(engine) as conn:
        operator_id = await conn.fetchval(
            "INSERT INTO operators (country_code, party_id, name_raw)"
            " VALUES ('GR', 'PPC', 'Test') RETURNING id"
        )
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city, postal_code,
                country, geom, publish, is_test, last_updated
            ) VALUES (
                'GR-COST-1', 'GR', 'PPC', $1, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $2
            )
            """,
            operator_id,
            NOW,
        )
        evse_id = await conn.fetchval(
            """
            INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated)
            VALUES ('GR-COST-1', 'EVSE1', 'AVAILABLE', $1, $1) RETURNING id
            """,
            NOW,
        )
        connector_id = await conn.fetchval(
            """
            INSERT INTO connectors (
                evse_id, ocpi_id, standard, format, power_type, max_voltage, max_amperage, kw,
                last_updated
            ) VALUES ($1, '1', 'IEC_62196_T2_COMBO', 'SOCKET', 'DC', 500, 300, 150.0, $2)
            RETURNING id
            """,
            evse_id,
            NOW,
        )
        import hashlib
        import json

        content_hash = hashlib.sha256(json.dumps(elements, sort_keys=True).encode()).hexdigest()
        tariff_id = await conn.fetchval(
            """
            INSERT INTO tariffs (content_hash, currency, type, elements, raw)
            VALUES ($1, 'EUR', 'AD_HOC_PAYMENT', $2, $2) RETURNING id
            """,
            content_hash,
            json.dumps(elements),
        )
        await conn.execute(
            "INSERT INTO connector_tariffs (connector_id, position, tariff_id) VALUES ($1, 0, $2)",
            connector_id,
            tariff_id,
        )
        return connector_id


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    settings = Settings(env="test", postgres_db=engine.url.database, _env_file=None)  # type: ignore[call-arg]
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


async def test_estimate_returns_the_golden_amount(engine: AsyncEngine, client: AsyncClient) -> None:
    connector_id = await _seed_connector_with_tariff(
        engine,
        elements=[{"price_components": [{"type": "ENERGY", "price": "0.45", "vat": "6"}]}],
    )
    r = await client.post(
        "/v1/cost/estimate",
        json={
            "connector_id": connector_id,
            "kwh": "30",
            "minutes": 30,
            "start_at": "2026-12-17T18:00:00+02:00",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == "14.31"
    assert body["tariff_id"] is not None


async def test_unknown_connector_is_404_problem_json(client: AsyncClient) -> None:
    r = await client.post(
        "/v1/cost/estimate",
        json={
            "connector_id": 999999,
            "kwh": "30",
            "minutes": 30,
            "start_at": "2026-12-17T18:00:00+02:00",
        },
    )
    assert r.status_code == 404
    assert r.json()["code"] == "tariff_not_found"
