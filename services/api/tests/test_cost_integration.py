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


async def _seed_connector_with_tariffs(engine: AsyncEngine, *, tariffs: list[dict]) -> int:
    """Seeds one connector with one or more current tariffs (``position`` 0, 1, ...).
    Each ``tariffs`` entry is ``{"elements": [...], "min_price": {...}, "max_price": {...}}``
    (the latter two optional) -- the raw OCPI tariff object shape (ADR 0014)."""
    import hashlib
    import json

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
        for position, raw_tariff in enumerate(tariffs):
            elements = raw_tariff["elements"]
            full = {
                "currency": "EUR",
                "type": "AD_HOC_PAYMENT",
                "elements": elements,
                **{k: v for k, v in raw_tariff.items() if k in ("min_price", "max_price")},
            }
            content_hash = hashlib.sha256(json.dumps(full, sort_keys=True).encode()).hexdigest()
            tariff_id = await conn.fetchval(
                """
                INSERT INTO tariffs (content_hash, currency, type, elements, raw)
                VALUES ($1, 'EUR', 'AD_HOC_PAYMENT', $2, $3) RETURNING id
                """,
                content_hash,
                json.dumps(elements),
                json.dumps(full),
            )
            await conn.execute(
                "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                " VALUES ($1, $2, $3)",
                connector_id,
                position,
                tariff_id,
            )
        return connector_id


async def _seed_connector_with_tariff(engine: AsyncEngine, *, elements: list[dict]) -> int:
    return await _seed_connector_with_tariffs(engine, tariffs=[{"elements": elements}])


@pytest.fixture
async def client(engine: AsyncEngine, redis_db: str) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_db, _env_file=None
    )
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


async def test_dual_tariff_connector_returns_a_range_and_alternatives(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    """DEI Blue case (decision N3): a connector with two current tariffs prices both
    and returns a "from-to" range instead of silently picking one."""
    connector_id = await _seed_connector_with_tariffs(
        engine,
        tariffs=[
            {"elements": [{"price_components": [{"type": "ENERGY", "price": "0.40", "vat": "6"}]}]},
            {"elements": [{"price_components": [{"type": "ENERGY", "price": "0.50", "vat": "6"}]}]},
        ],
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
    assert body["multiple_tariffs"] is True
    assert body["range_net"] == ["12.00", "15.00"]
    assert body["range_total"] == ["12.72", "15.90"]
    assert len(body["alternatives"]) == 1
    assert body["alternatives"][0]["total"] == "15.90"


async def test_single_tariff_connector_has_no_range(
    engine: AsyncEngine, client: AsyncClient
) -> None:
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
    body = r.json()
    assert body["multiple_tariffs"] is False
    assert body["range_net"] is None
    assert body["alternatives"] == []
