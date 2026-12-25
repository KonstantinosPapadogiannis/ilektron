"""``POST /api/v1/cost/estimate`` against the real schema (``make up``, Postgres on :5442)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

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


async def _seed_connector_with_tariffs(
    engine: AsyncEngine,
    *,
    tariffs: list[dict],
    time_zone: str | None = None,
    positions: list[int] | None = None,
) -> int:
    """Seeds one connector with one or more current tariffs, inserted in list order (so
    their ids rise with it) at ``positions``, by default 0, 1, ... .
    Each ``tariffs`` entry is ``{"elements": [...], "min_price": {...}, "max_price": {...}}``
    (the latter two optional) -- the raw OCPI tariff object shape (ADR 0014).
    ``time_zone`` is the location's IANA zone, as the registry gives it (or not)."""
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
                country, geom, publish, is_test, last_updated, time_zone
            ) VALUES (
                'GR-COST-1', 'GR', 'PPC', $1, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $2, $3
            )
            """,
            operator_id,
            NOW,
            time_zone,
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
        for position, raw_tariff in zip(positions or range(len(tariffs)), tariffs, strict=True):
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


async def _seed_connector_with_tariff(
    engine: AsyncEngine, *, elements: list[dict], time_zone: str | None = None
) -> int:
    return await _seed_connector_with_tariffs(
        engine, tariffs=[{"elements": elements}], time_zone=time_zone
    )


async def _tariff_ids(engine: AsyncEngine, connector_id: int) -> list[int]:
    """The connector's tariff ids in the order they were seeded."""
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT tariff_id FROM connector_tariffs WHERE connector_id = $1 ORDER BY tariff_id",
            connector_id,
        )
    return [r["tariff_id"] for r in rows]


def _energy(price: str, **extra: Any) -> dict:
    """A tariff of one ENERGY component at ``price`` €/kWh before VAT of 6 %."""
    return {
        "elements": [{"price_components": [{"type": "ENERGY", "price": price, "vat": "6"} | extra]}]
    }


async def _estimate(client: AsyncClient, connector_id: int, kwh: str = "30") -> dict:
    r = await client.post(
        "/v1/cost/estimate",
        json={
            "connector_id": connector_id,
            "kwh": kwh,
            "minutes": 30,
            "start_at": "2026-12-17T18:00:00+02:00",
        },
    )
    assert r.status_code == 200, r.text
    body: dict = r.json()
    return body


def _alternatives(body: dict) -> list[tuple[int, str]]:
    return [(a["tariff_id"], a["total"]) for a in body["alternatives"]]


# The brief's time-of-use case (features.md §M1): 0.40 €/kWh 07:00-23:00, 0.30 €/kWh
# 23:00-07:00, VAT 6 %. 20 kWh over 60 minutes from 22:30 local bill 10 kWh at each
# rate, 7.00 € net and 7.42 € with VAT; all 20 at the day rate would be 8.48 €.
DAY_NIGHT = [
    {
        "price_components": [{"type": "ENERGY", "price": "0.40", "vat": "6"}],
        "restrictions": {"start_time": "07:00", "end_time": "23:00"},
    },
    {
        "price_components": [{"type": "ENERGY", "price": "0.30", "vat": "6"}],
        "restrictions": {"start_time": "23:00", "end_time": "07:00"},
    },
]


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


@pytest.mark.parametrize("dearest_at", [0, 1])
async def test_dual_tariff_connector_returns_the_dearest_with_a_range_and_the_other(
    engine: AsyncEngine, client: AsyncClient, dearest_at: int
) -> None:
    """DEI Blue case (decision N3): a connector with two current tariffs prices both
    and returns a "from-to" range instead of silently picking one. The estimate itself
    is the dearest, wherever the feed lists it: DEI Blue's order changes between syncs
    (ADR 0032)."""
    connector_id = await _seed_connector_with_tariffs(
        engine,
        tariffs=[_energy("0.40"), _energy("0.50")],
        positions=[1 - dearest_at, dearest_at],
    )
    cheaper, dearer = await _tariff_ids(engine, connector_id)
    body = await _estimate(client, connector_id)
    assert body["multiple_tariffs"] is True
    assert body["range_net"] == ["12.00", "15.00"]
    assert body["range_total"] == ["12.72", "15.90"]
    assert (body["tariff_id"], body["net"], body["total"]) == (dearer, "15.00", "15.90")
    assert _alternatives(body) == [(cheaper, "12.72")]


async def test_alternatives_run_from_the_cheapest(engine: AsyncEngine, client: AsyncClient) -> None:
    connector_id = await _seed_connector_with_tariffs(
        engine, tariffs=[_energy("0.45"), _energy("0.50"), _energy("0.40")]
    )
    middle, dearest, cheapest = await _tariff_ids(engine, connector_id)
    body = await _estimate(client, connector_id)
    assert (body["tariff_id"], body["total"]) == (dearest, "15.90")
    assert _alternatives(body) == [(cheapest, "12.72"), (middle, "14.31")]


async def test_equal_totals_put_the_lower_tariff_id_on_top(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    """Two contents with one price (the second states its step size): the lower id is
    the estimate, whatever position the feed gives it."""
    connector_id = await _seed_connector_with_tariffs(
        engine, tariffs=[_energy("0.40"), _energy("0.40", step_size=1)], positions=[1, 0]
    )
    lower, higher = await _tariff_ids(engine, connector_id)
    body = await _estimate(client, connector_id)
    assert (body["tariff_id"], body["total"]) == (lower, "12.72")
    assert _alternatives(body) == [(higher, "12.72")]


async def test_the_dearest_is_the_dearest_for_this_session(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    """A tariff with a start fee is the dearer for a short charge and the cheaper for a
    long one: 2.00 + 0.30/kWh against 0.40/kWh, both before VAT of 6 %."""
    with_fee = {
        "elements": [
            {
                "price_components": [
                    {"type": "FLAT", "price": "2.00", "vat": "6"},
                    {"type": "ENERGY", "price": "0.30", "vat": "6"},
                ]
            }
        ]
    }
    connector_id = await _seed_connector_with_tariffs(engine, tariffs=[_energy("0.40"), with_fee])
    energy_only, fee = await _tariff_ids(engine, connector_id)

    short = await _estimate(client, connector_id, kwh="10")
    assert (short["tariff_id"], short["total"]) == (fee, "5.30")
    assert _alternatives(short) == [(energy_only, "4.24")]

    long = await _estimate(client, connector_id, kwh="40")
    assert (long["tariff_id"], long["total"]) == (energy_only, "16.96")
    assert _alternatives(long) == [(fee, "14.84")]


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


async def _day_night_total(
    engine: AsyncEngine, client: AsyncClient, start_at: str, time_zone: str | None
) -> str:
    connector_id = await _seed_connector_with_tariff(
        engine, elements=DAY_NIGHT, time_zone=time_zone
    )
    r = await client.post(
        "/v1/cost/estimate",
        json={"connector_id": connector_id, "kwh": "20", "minutes": 60, "start_at": start_at},
    )
    assert r.status_code == 200, r.text
    return r.json()["total"]


async def test_day_night_tariff_with_an_athens_offset(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    """The fixed offset pydantic parses ``+02:00`` into used to reach the engine's
    time-of-day comparison as an aware time: a TypeError, then a 500."""
    total = await _day_night_total(engine, client, "2026-12-17T22:30:00+02:00", "Europe/Athens")
    assert total == "7.42"


async def test_day_night_tariff_reads_a_utc_start_in_the_station_zone(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # 20:30Z is 22:30 in Athens in winter; read as 20:30 it would all be day rate, 8.48 €.
    total = await _day_night_total(engine, client, "2026-12-17T20:30:00Z", "Europe/Athens")
    assert total == "7.42"


async def test_day_night_tariff_follows_summer_time(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # Athens is UTC+3 in July: 19:30Z is 22:30 there.
    total = await _day_night_total(engine, client, "2027-07-15T19:30:00Z", "Europe/Athens")
    assert total == "7.42"


async def test_day_night_tariff_in_a_registry_zone_other_than_athens(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # The registry gives some Greek stations Europe/Sofia, whose rules are Athens' own.
    total = await _day_night_total(engine, client, "2026-12-17T20:30:00Z", "Europe/Sofia")
    assert total == "7.42"


async def test_day_night_tariff_uses_the_station_zone_not_a_fixed_one(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # 20:30Z is 20:30 in London in December: the whole hour at the day rate.
    total = await _day_night_total(engine, client, "2026-12-17T20:30:00Z", "Europe/London")
    assert total == "8.48"


async def test_day_night_tariff_without_a_station_zone_falls_back_to_athens(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    total = await _day_night_total(engine, client, "2026-12-17T20:30:00Z", None)
    assert total == "7.42"


async def test_day_night_tariff_with_an_unknown_station_zone_falls_back_to_athens(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    total = await _day_night_total(engine, client, "2026-12-17T20:30:00Z", "Mars/Olympus")
    assert total == "7.42"


async def test_day_night_tariff_reads_a_naive_start_as_station_wall_time(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    total = await _day_night_total(engine, client, "2026-12-17T22:30:00", "Europe/Athens")
    assert total == "7.42"


async def test_day_night_tariff_reads_a_naive_start_on_a_station_clock_of_its_own(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    """22:30 on a London station's clock, not the machine's: with the Athens case above,
    a naive time read in the process's own zone fails one of the two wherever it runs."""
    total = await _day_night_total(engine, client, "2026-12-17T22:30:00", "Europe/London")
    assert total == "7.42"
