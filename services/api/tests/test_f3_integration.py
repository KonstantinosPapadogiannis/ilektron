"""Φ3 public read-only endpoints against the real schema (``make up``, Postgres on
:5442): ``/stations/summary``, ``/networks``, ``/search``, ``/meta``, ``/sync/status``,
``/sources``, ``/stations/{id}/tariffs``, ``/stations/{id}/history``.

Reuses the seeding style of ``test_stations_integration.py`` rather than its fixtures
directly, so this file stays runnable on its own.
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
    name: str = "Σταθμός δοκιμής",
    address: str = "Οδός 1",
    city: str = "Αθήνα",
    evse_status: str = "AVAILABLE",
    brand: tuple[str, str] | None = None,
    power_type: str = "DC",
    kw: float | None = 150.0,
    standard: str = "IEC_62196_T2_COMBO",
) -> tuple[int, int]:
    """Returns ``(evse_id, connector_id)``."""
    async with driver_connection(engine) as conn:
        operator_id = await conn.fetchval(
            """
            INSERT INTO operators (country_code, party_id, name_raw)
            VALUES ('GR', 'PPC', $1) RETURNING id
            """,
            f"Test operator for {location_id}",
        )
        await conn.execute(
            "INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)"
            " VALUES ($1, $2, $3)",
            operator_id,
            FRESH,
            NOW,
        )
        brand_id = None
        if brand is not None:
            slug, display_name = brand
            brand_id = await conn.fetchval(
                """
                INSERT INTO brands (slug, display_name, source) VALUES ($1, $2, 'test')
                ON CONFLICT (slug) DO UPDATE SET slug = EXCLUDED.slug
                RETURNING id
                """,
                slug,
                display_name,
            )
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, brand_id, name, address, city,
                postal_code, country, geom, publish, is_test, last_updated
            ) VALUES (
                $1, 'GR', 'PPC', $2, $7, $4, $5, $6, '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $3
            )
            """,
            location_id,
            operator_id,
            FRESH,
            name,
            address,
            city,
            brand_id,
        )
        evse_id = await conn.fetchval(
            "INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated)"
            " VALUES ($1, 'EVSE1', $2, $3, $3) RETURNING id",
            location_id,
            evse_status,
            FRESH,
        )
        connector_id = await conn.fetchval(
            """
            INSERT INTO connectors (
                evse_id, ocpi_id, standard, format, power_type, max_voltage, max_amperage, kw,
                last_updated
            ) VALUES ($1, '1', $5, 'SOCKET', $3, 500, 300, $4, $2)
            RETURNING id
            """,
            evse_id,
            FRESH,
            power_type,
            kw,
            standard,
        )
        return evse_id, connector_id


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


# ---- /stations/summary ----


async def test_summary_counts_stations_and_evses(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-SUM-1", brand=("dei-blue", "DEI Blue"))
    await _seed_station(engine, location_id="GR-SUM-2")
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["total_stations"] == 2
    assert body["total_evses"] == 2
    assert body["evses_by_effective_status"] == {"AVAILABLE": 2}
    assert body["stations_by_brand"]["DEI Blue"] == 1
    assert body["stations_by_brand"]["χωρίς δίκτυο"] == 1


async def test_summary_on_an_empty_database_is_all_zeroes(client: AsyncClient) -> None:
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["total_stations"] == 0
    assert body["total_evses"] == 0
    assert body["evses_by_effective_status"] == {}
    assert body["stations_by_brand"] == {}
    assert body["most_powerful"] == []
    assert body["dc_50kw_plus"] == 0
    assert body["dc_150kw_plus"] == 0
    assert body["sockets"] == []


async def test_summary_most_powerful_ranks_dc_stations_by_kw_and_skips_ac_only(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-POW-1", name="Σταθμός 150", kw=150.0)
    await _seed_station(engine, location_id="GR-POW-2", name="Σταθμός 300", kw=300.0)
    await _seed_station(engine, location_id="GR-POW-3", name="Σταθμός AC", power_type="AC", kw=22.0)
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    body = r.json()
    assert [s["id"] for s in body["most_powerful"]] == ["GR-POW-2", "GR-POW-1"]
    assert body["most_powerful"][0]["max_dc_kw"] == "300.0"
    assert body["most_powerful"][0]["address"]["city"] == "Αθήνα"


async def test_summary_most_powerful_is_capped_at_five(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    for i, kw in enumerate([50.0, 100.0, 150.0, 200.0, 250.0, 300.0]):
        await _seed_station(engine, location_id=f"GR-POW-CAP-{i}", kw=kw)
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    body = r.json()
    assert len(body["most_powerful"]) == 5
    assert body["most_powerful"][0]["max_dc_kw"] == "300.0"


async def test_summary_dc_thresholds_count_stations_not_connectors(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-THR-150", kw=150.0)
    await _seed_station(engine, location_id="GR-THR-50", kw=50.0)
    await _seed_station(engine, location_id="GR-THR-22", kw=22.0)
    await _seed_station(engine, location_id="GR-THR-AC", power_type="AC", kw=43.0)
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["dc_50kw_plus"] == 2
    assert body["dc_150kw_plus"] == 1


async def test_summary_sockets_shortens_the_ocpi_standard_and_counts_connectors(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-SOCK-1", standard="IEC_62196_T2")
    await _seed_station(engine, location_id="GR-SOCK-2", standard="IEC_62196_T2")
    await _seed_station(engine, location_id="GR-SOCK-3", standard="IEC_62196_T2_COMBO")
    await _seed_station(engine, location_id="GR-SOCK-4", standard="CHADEMO")
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    sockets = {s["socket"]: s["count"] for s in r.json()["sockets"]}
    assert sockets == {"T2": 2, "T2_COMBO": 1, "CHADEMO": 1}


# ---- /networks ----


async def test_networks_lists_brands_with_station_counts(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-NET-1", brand=("dei-blue", "DEI Blue"))
    await _seed_station(engine, location_id="GR-NET-2", brand=("dei-blue", "DEI Blue"))
    await _seed_station(engine, location_id="GR-NET-3", brand=("nrg", "nrg"))
    r = await client.get("/v1/networks")
    assert r.status_code == 200
    items = {n["slug"]: n for n in r.json()["items"]}
    assert items["dei-blue"]["station_count"] == 2
    assert items["dei-blue"]["display_name"] == "DEI Blue"
    assert items["nrg"]["station_count"] == 1


async def test_networks_excludes_unbranded_stations(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-NET-UNBRANDED")
    r = await client.get("/v1/networks")
    assert r.status_code == 200
    assert r.json()["items"] == []


# ---- /search ----


async def test_search_matches_name_address_or_city(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-SRCH-1", name="Σταθμός Γλυφάδας", city="Γλυφάδα")
    await _seed_station(engine, location_id="GR-SRCH-2", name="Άλλος σταθμός", city="Πάτρα")

    r = await client.get("/v1/search", params={"q": "Γλυφάδ"})
    assert r.status_code == 200
    ids = {item["id"] for item in r.json()["items"]}
    assert ids == {"GR-SRCH-1"}


async def test_search_escapes_like_wildcards(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-SRCH-WILD", name="100% Σταθμός")
    await _seed_station(engine, location_id="GR-SRCH-OTHER", name="Άλλο όνομα")

    r = await client.get("/v1/search", params={"q": "100%"})
    assert r.status_code == 200
    ids = {item["id"] for item in r.json()["items"]}
    assert ids == {"GR-SRCH-WILD"}


async def test_search_with_no_match_returns_an_empty_list(client: AsyncClient) -> None:
    r = await client.get("/v1/search", params={"q": "δεν υπάρχει πουθενά"})
    assert r.status_code == 200
    assert r.json()["items"] == []


# ---- /meta, /sync/status, /sources ----


async def test_sources_lists_every_ingested_source_with_its_license(
    client: AsyncClient,
) -> None:
    r = await client.get("/v1/sources")
    assert r.status_code == 200
    sources = {s["name"]: s for s in r.json()["items"]}
    licenses = {name: s["license"] for name, s in sources.items()}
    assert licenses["ΜΥΦΑΗ -- Μητρώο Υποδομών Φόρτισης Ηλεκτρικών Αυτοκινήτων"] == "CC BY 4.0"
    assert licenses["OpenStreetMap"] == "ODbL"
    assert licenses["Open EV Data"] == "MIT (with attribution requirement)"
    # The wording its LICENSE asks for: the name and the repository's URL.
    assert sources["Open EV Data"]["attribution"] == (
        "Open EV Data (https://github.com/KilowattApp/open-ev-data)"
    )


async def test_sync_status_is_empty_with_no_sync_runs_yet(client: AsyncClient) -> None:
    r = await client.get("/v1/sync/status")
    assert r.status_code == 200
    assert r.json()["latest"] == []


async def test_sync_status_reports_the_latest_run_per_feed(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute(
            """
            INSERT INTO sync_runs (feed, started_at, finished_at, outcome, duration_ms)
            VALUES
                ('static', $1, $1, 'ok', 100),
                ('dynamic', $2, $2, 'ok', 50),
                ('dynamic', $3, $3, 'not_modified', 10)
            """,
            NOW - timedelta(hours=1),
            NOW - timedelta(minutes=10),
            NOW,
        )
    r = await client.get("/v1/sync/status")
    assert r.status_code == 200
    latest = {row["feed"]: row for row in r.json()["latest"]}
    assert latest["static"]["outcome"] == "ok"
    assert latest["dynamic"]["outcome"] == "not_modified"


async def test_meta_bundles_api_version_sync_status_and_sources(client: AsyncClient) -> None:
    r = await client.get("/v1/meta")
    assert r.status_code == 200
    body = r.json()
    assert body["api_version"] == "v1"
    assert body["sync_status"]["latest"] == []
    assert len(body["sources"]["items"]) == 3


# ---- /stations/{id}/tariffs ----


async def test_station_tariffs_lists_the_connectors_current_tariff(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    _, connector_id = await _seed_station(engine, location_id="GR-TAR-1")
    async with driver_connection(engine) as conn:
        tariff_id = await conn.fetchval(
            """
            INSERT INTO tariffs (content_hash, currency, type, elements, raw)
            VALUES ('hash-1', 'EUR', 'REGULAR',
                '[{"price_components": [{"type": "ENERGY", "price": 0.45}]}]', '{}')
            RETURNING id
            """
        )
        await conn.execute(
            "INSERT INTO connector_tariffs (connector_id, position, tariff_id) VALUES ($1, 0, $2)",
            connector_id,
            tariff_id,
        )

    r = await client.get("/v1/stations/GR-TAR-1/tariffs")
    assert r.status_code == 200
    body = r.json()
    assert body["station_id"] == "GR-TAR-1"
    assert len(body["tariffs"]) == 1
    tariff = body["tariffs"][0]
    assert tariff["connector_id"] == connector_id
    assert tariff["currency"] == "EUR"
    assert tariff["elements"][0]["price_components"][0]["price"] == 0.45


async def test_station_tariffs_lists_every_current_tariff_on_a_dual_tariff_connector(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    _, connector_id = await _seed_station(engine, location_id="GR-TAR-DUAL")
    async with driver_connection(engine) as conn:
        for position, price in ((0, 0.45), (1, 0.55)):
            tariff_id = await conn.fetchval(
                """
                INSERT INTO tariffs (content_hash, currency, type, elements, raw)
                VALUES ($1, 'EUR', 'REGULAR',
                    $2::jsonb, '{}')
                RETURNING id
                """,
                f"hash-dual-{position}",
                f'[{{"price_components": [{{"type": "ENERGY", "price": {price}}}]}}]',
            )
            await conn.execute(
                "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                " VALUES ($1, $2, $3)",
                connector_id,
                position,
                tariff_id,
            )

    r = await client.get("/v1/stations/GR-TAR-DUAL/tariffs")
    assert r.status_code == 200
    body = r.json()
    assert [t["position"] for t in body["tariffs"]] == [0, 1]


async def test_station_tariffs_on_a_connector_with_no_tariff_is_an_empty_list(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-TAR-NONE")
    r = await client.get("/v1/stations/GR-TAR-NONE/tariffs")
    assert r.status_code == 200
    assert r.json()["tariffs"] == []


async def test_station_tariffs_on_an_unknown_station_is_404(client: AsyncClient) -> None:
    r = await client.get("/v1/stations/does-not-exist/tariffs")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


# ---- /stations/{id}/history ----


async def test_station_history_lists_status_events_newest_first(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    evse_id, _ = await _seed_station(engine, location_id="GR-HIST-1")
    async with driver_connection(engine) as conn:
        sync_run_id = await conn.fetchval(
            "INSERT INTO sync_runs (feed, started_at, finished_at, outcome, duration_ms)"
            " VALUES ('dynamic', $1, $1, 'ok', 10) RETURNING id",
            NOW,
        )
        await conn.execute(
            """
            INSERT INTO status_events
                (evse_id, observed_at, status, previous_status, source_last_updated, sync_run_id)
            VALUES
                ($1, $2, 'CHARGING', 'AVAILABLE', $2, $3),
                ($1, $4, 'AVAILABLE', NULL, $4, $3)
            """,
            evse_id,
            NOW,
            sync_run_id,
            NOW - timedelta(hours=1),
        )

    r = await client.get("/v1/stations/GR-HIST-1/history")
    assert r.status_code == 200
    body = r.json()
    assert body["station_id"] == "GR-HIST-1"
    assert [e["status"] for e in body["events"]] == ["CHARGING", "AVAILABLE"]
    assert body["next_cursor"] is None


async def test_station_history_paginates_with_a_cursor(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    evse_id, _ = await _seed_station(engine, location_id="GR-HIST-PAGE")
    async with driver_connection(engine) as conn:
        sync_run_id = await conn.fetchval(
            "INSERT INTO sync_runs (feed, started_at, finished_at, outcome, duration_ms)"
            " VALUES ('dynamic', $1, $1, 'ok', 10) RETURNING id",
            NOW,
        )
        for i in range(3):
            await conn.execute(
                """
                INSERT INTO status_events
                    (evse_id, observed_at, status, previous_status, source_last_updated,
                     sync_run_id)
                VALUES ($1, $2, $3, NULL, $2, $4)
                """,
                evse_id,
                NOW - timedelta(minutes=i),
                f"STATUS_{i}",
                sync_run_id,
            )

    first = await client.get("/v1/stations/GR-HIST-PAGE/history", params={"limit": 2})
    assert first.status_code == 200
    first_body = first.json()
    assert [e["status"] for e in first_body["events"]] == ["STATUS_0", "STATUS_1"]
    assert first_body["next_cursor"] is not None

    second = await client.get(
        "/v1/stations/GR-HIST-PAGE/history",
        params={"limit": 2, "cursor": first_body["next_cursor"]},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert [e["status"] for e in second_body["events"]] == ["STATUS_2"]
    assert second_body["next_cursor"] is None


async def test_station_history_rejects_an_invalid_cursor(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-HIST-BADCURSOR")
    r = await client.get(
        "/v1/stations/GR-HIST-BADCURSOR/history", params={"cursor": "not-a-cursor"}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_cursor"


async def test_station_history_on_an_unknown_station_is_404(client: AsyncClient) -> None:
    r = await client.get("/v1/stations/does-not-exist/history")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"
