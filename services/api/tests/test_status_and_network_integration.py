"""``GET /v1/status`` and ``GET /v1/networks/{slug}`` (Φ3-T6, ADR 0017) against the real
schema (``make up``, Postgres on :5442, Redis db 15).

Both report ``effective_status``, so the clock is pinned (``get_now`` overridden) the
same way as in ``test_stations_integration.py``: DAY is inside N1's day window, NIGHT
after 23:00, under the night rule (ADR 0031). The seeding helper is this file's own, so
it stays runnable on its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.main import create_app
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings
from ilektron_common.staleness import ATHENS
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

DAY = datetime(2026, 12, 17, 12, 0, tzinfo=ATHENS)
NIGHT = datetime(2026, 12, 17, 23, 30, tzinfo=ATHENS)
FRESH = DAY - timedelta(minutes=5)
STALE = DAY - timedelta(hours=3)

CCS_150 = ("AVAILABLE", "DC", 150.0, "IEC_62196_T2_COMBO")
T2_22 = ("AVAILABLE", "AC_3_PHASE", 22.0, "IEC_62196_T2")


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
    operator_last_change_at: datetime | None = FRESH,
    brand: tuple[str, str] | None = None,
    evses: tuple[tuple[str, str, float | None, str], ...] = (CCS_150,),
) -> list[int]:
    """One location with one operator of its own and, per ``(status, power_type, kw,
    standard)`` in ``evses``, one EVSE with one connector. Returns the connector ids."""
    async with driver_connection(engine) as conn:
        operator_id = await conn.fetchval(
            "INSERT INTO operators (country_code, party_id, name_raw)"
            " VALUES ('GR', 'PPC', $1) RETURNING id",
            f"Test operator for {location_id}",
        )
        await conn.execute(
            "INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)"
            " VALUES ($1, $2, $3)",
            operator_id,
            operator_last_change_at,
            DAY,
        )
        brand_id = None
        if brand is not None:
            brand_id = await conn.fetchval(
                """
                INSERT INTO brands (slug, display_name, source) VALUES ($1, $2, 'test')
                ON CONFLICT (slug) DO UPDATE SET slug = EXCLUDED.slug
                RETURNING id
                """,
                *brand,
            )
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, brand_id, name, address, city,
                postal_code, country, geom, publish, is_test, last_updated
            ) VALUES (
                $1, 'GR', 'PPC', $2, $3, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $4
            )
            """,
            location_id,
            operator_id,
            brand_id,
            FRESH,
        )
        connector_ids = []
        for i, (status, power_type, kw, standard) in enumerate(evses):
            evse_id = await conn.fetchval(
                "INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated)"
                " VALUES ($1, $2, $3, $4, $4) RETURNING id",
                location_id,
                f"EVSE{i + 1}",
                status,
                FRESH,
            )
            connector_ids.append(
                await conn.fetchval(
                    """
                    INSERT INTO connectors (
                        evse_id, ocpi_id, standard, format, power_type, max_voltage,
                        max_amperage, kw, last_updated
                    ) VALUES ($1, '1', $2, 'SOCKET', $3, 500, 300, $4, $5)
                    RETURNING id
                    """,
                    evse_id,
                    standard,
                    power_type,
                    kw,
                    FRESH,
                )
            )
        return connector_ids


async def _execute(engine: AsyncEngine, sql: str, *args: object) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute(sql, *args)


async def _add_tariffs(engine: AsyncEngine, connector_id: int, count: int = 1) -> None:
    async with driver_connection(engine) as conn:
        for position in range(count):
            tariff_id = await conn.fetchval(
                """
                INSERT INTO tariffs (content_hash, currency, type, elements, raw)
                VALUES ($1, 'EUR', 'REGULAR',
                    '[{"price_components": [{"type": "ENERGY", "price": 0.45}]}]', '{}')
                RETURNING id
                """,
                f"hash-{connector_id}-{position}",
            )
            await conn.execute(
                "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                " VALUES ($1, $2, $3)",
                connector_id,
                position,
                tariff_id,
            )


@dataclass
class FrozenClock:
    now: datetime = DAY


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock()


@pytest.fixture
async def client(
    engine: AsyncEngine, clock: FrozenClock, redis_db: str
) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_db, _env_file=None
    )
    app = create_app(settings)
    app.dependency_overrides[get_now] = lambda: clock.now
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


def _ids(*ids: str) -> list[tuple[str, str]]:
    return [("ids", i) for i in ids]


# ---- /status ----


async def test_status_lists_each_evse_effective_status_in_the_order_asked(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-A", evses=(CCS_150, ("CHARGING", *T2_22[1:])))
    await _seed_station(engine, location_id="GR-ST-B", evses=(("OUTOFORDER", *T2_22[1:]),))
    r = await client.get("/v1/status", params=_ids("GR-ST-B", "GR-ST-A"))
    assert r.status_code == 200
    body = r.json()
    assert [s["id"] for s in body["items"]] == ["GR-ST-B", "GR-ST-A"]
    assert [e["effective_status"] for e in body["items"][1]["evses"]] == ["AVAILABLE", "CHARGING"]
    assert body["items"][0]["evses"][0]["effective_status"] == "OUTOFORDER"
    assert body["items"][0]["evses"][0]["stale"] is False
    assert body["missing"] == []


async def test_status_leaves_out_the_raw_ocpi_status(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-RAW")
    r = await client.get("/v1/status", params=_ids("GR-ST-RAW"))
    evse = r.json()["items"][0]["evses"][0]
    assert set(evse) == {"id", "effective_status", "stale", "last_updated"}


async def test_status_masks_a_quiet_operator_as_unknown_inside_the_n1_window(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-QUIET", operator_last_change_at=STALE)
    r = await client.get("/v1/status", params=_ids("GR-ST-QUIET"))
    evse = r.json()["items"][0]["evses"][0]
    assert evse["effective_status"] == "UNKNOWN"
    assert evse["stale"] is True


async def test_status_reports_unknown_and_hidden_ids_as_missing(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    for location_id in ("GR-ST-SHOWN", "GR-ST-REMOVED", "GR-ST-UNPUBLISHED", "GR-ST-TEST"):
        await _seed_station(engine, location_id=location_id)
    await _execute(engine, "UPDATE locations SET removed_at = $1 WHERE id = 'GR-ST-REMOVED'", DAY)
    await _execute(engine, "UPDATE locations SET publish = false WHERE id = 'GR-ST-UNPUBLISHED'")
    await _execute(engine, "UPDATE locations SET is_test = true WHERE id = 'GR-ST-TEST'")
    asked = ("GR-ST-TEST", "GR-ST-SHOWN", "GR-NOPE", "GR-ST-REMOVED", "GR-ST-UNPUBLISHED")
    r = await client.get("/v1/status", params=_ids(*asked))
    assert r.status_code == 200
    body = r.json()
    assert [s["id"] for s in body["items"]] == ["GR-ST-SHOWN"]
    assert body["missing"] == ["GR-ST-TEST", "GR-NOPE", "GR-ST-REMOVED", "GR-ST-UNPUBLISHED"]


async def test_status_leaves_out_a_removed_evse(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-ST-EVSE", evses=(CCS_150, T2_22))
    await _execute(engine, "UPDATE evses SET removed_at = $1 WHERE ocpi_uid = 'EVSE2'", DAY)
    r = await client.get("/v1/status", params=_ids("GR-ST-EVSE"))
    assert len(r.json()["items"][0]["evses"]) == 1


async def test_status_takes_ids_with_a_space_or_a_comma(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # OCPI location ids are CiString(36): the live feed already has "GR-HEC-SR010 t", and
    # nothing rules out a comma, so ids are repeated parameters, never a joined list.
    await _seed_station(engine, location_id="GR-HEC-SR010 t")
    await _seed_station(engine, location_id="GR-ST-1,2")
    r = await client.get("/v1/status", params=_ids("GR-HEC-SR010 t", "GR-ST-1,2"))
    assert [s["id"] for s in r.json()["items"]] == ["GR-HEC-SR010 t", "GR-ST-1,2"]


async def test_status_answers_a_repeated_id_once(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-ST-TWICE")
    r = await client.get(
        "/v1/status", params=_ids("GR-ST-TWICE", "GR-NOPE", "GR-ST-TWICE", "GR-NOPE")
    )
    body = r.json()
    assert [s["id"] for s in body["items"]] == ["GR-ST-TWICE"]
    assert body["missing"] == ["GR-NOPE"]


async def test_status_without_ids_is_422_problem_json(client: AsyncClient) -> None:
    r = await client.get("/v1/status")
    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert r.json()["code"] == "validation_failed"


async def test_status_takes_up_to_100_ids(client: AsyncClient) -> None:
    hundred = [f"GR-NOPE-{i}" for i in range(100)]
    assert (await client.get("/v1/status", params=_ids(*hundred))).status_code == 200
    r = await client.get("/v1/status", params=_ids(*hundred, "GR-NOPE-100"))
    assert r.status_code == 422
    assert r.json()["code"] == "validation_failed"


async def test_status_is_revalidated_on_every_poll(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-CC")
    r = await client.get("/v1/status", params=_ids("GR-ST-CC"))
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["etag"].startswith('"')


async def test_status_if_none_match_on_an_unchanged_body_is_304(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-304")
    etag = (await client.get("/v1/status", params=_ids("GR-ST-304"))).headers["etag"]
    r = await client.get("/v1/status", params=_ids("GR-ST-304"), headers={"if-none-match": etag})
    assert r.status_code == 304
    assert r.content == b""
    assert r.headers["etag"] == etag
    assert r.headers["cache-control"] == "no-cache"


async def test_status_etag_changes_when_an_evse_changes_status(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-ST-CHANGE")
    etag = (await client.get("/v1/status", params=_ids("GR-ST-CHANGE"))).headers["etag"]
    await _execute(
        engine, "UPDATE evses SET status = 'CHARGING' WHERE location_id = 'GR-ST-CHANGE'"
    )
    r = await client.get("/v1/status", params=_ids("GR-ST-CHANGE"), headers={"if-none-match": etag})
    assert r.status_code == 200
    assert r.headers["etag"] != etag
    assert r.json()["items"][0]["evses"][0]["effective_status"] == "CHARGING"


async def test_status_etag_changes_at_07_00_without_a_row_changing(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    # The body depends on the clock as well as the rows, so the ETag is taken over the
    # body: a fingerprint of the rows alone would answer 304 at 07:00 and keep showing
    # a quiet operator's last status as live. The operator was fresh at 23:00 (a change
    # at 22:30), so the night left it unmasked; at 07:00 the day rule masks it.
    await _seed_station(
        engine,
        location_id="GR-ST-0700",
        operator_last_change_at=datetime(2026, 12, 17, 22, 30, tzinfo=ATHENS),
    )
    clock.now = datetime(2026, 12, 18, 6, 59, tzinfo=ATHENS)
    night = await client.get("/v1/status", params=_ids("GR-ST-0700"))
    assert night.json()["items"][0]["evses"][0]["effective_status"] == "AVAILABLE"
    clock.now = datetime(2026, 12, 18, 7, 0, tzinfo=ATHENS)
    r = await client.get(
        "/v1/status", params=_ids("GR-ST-0700"), headers={"if-none-match": night.headers["etag"]}
    )
    assert r.status_code == 200
    assert r.headers["etag"] != night.headers["etag"]
    assert r.json()["items"][0]["evses"][0]["effective_status"] == "UNKNOWN"


# ---- /networks/{slug} ----


async def test_network_counts_its_stations_evses_and_dc(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    dei = ("dei-blue", "DEI Blue")
    await _seed_station(engine, location_id="GR-NW-1", brand=dei, evses=(CCS_150, T2_22))
    await _seed_station(engine, location_id="GR-NW-2", brand=dei, evses=(T2_22,))
    await _seed_station(engine, location_id="GR-NW-OTHER", brand=("nrg", "nrg"))
    r = await client.get("/v1/networks/dei-blue")
    assert r.status_code == 200
    body = r.json()
    assert body["slug"] == "dei-blue"
    assert body["display_name"] == "DEI Blue"
    assert body["station_count"] == 2
    assert body["evse_count"] == 3
    assert body["evses_by_effective_status"] == {"AVAILABLE": 3}
    assert body["dc_station_count"] == 1
    assert body["max_dc_kw"] == "150.0"
    assert body["sockets"] == [{"socket": "T2", "count": 2}, {"socket": "T2_COMBO", "count": 1}]


async def test_network_counts_quiet_operators_as_unknown_by_day_and_through_the_night(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    blink = ("blink", "BLINK")
    await _seed_station(engine, location_id="GR-NW-FRESH", brand=blink)
    await _seed_station(
        engine, location_id="GR-NW-QUIET", brand=blink, operator_last_change_at=STALE
    )
    await _seed_station(
        engine, location_id="GR-NW-NEVER", brand=blink, operator_last_change_at=None
    )
    day = (await client.get("/v1/networks/blink")).json()
    assert day["evses_by_effective_status"] == {"AVAILABLE": 1, "UNKNOWN": 2}
    clock.now = NIGHT
    night = (await client.get("/v1/networks/blink")).json()
    # By 23:30 even GR-NW-FRESH (last change 11:55) is quiet since before 21:00.
    assert night["evses_by_effective_status"] == {"UNKNOWN": 3}


async def test_network_counts_the_connectors_with_a_published_tariff(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    joltie = ("joltie", "Joltie")
    priced, dual, _ = await _seed_station(
        engine, location_id="GR-NW-TAR", brand=joltie, evses=(CCS_150, CCS_150, T2_22)
    )
    await _add_tariffs(engine, priced)
    await _add_tariffs(engine, dual, count=2)
    body = (await client.get("/v1/networks/joltie")).json()
    assert body["connector_count"] == 3
    assert body["connectors_with_tariff"] == 2


async def test_network_leaves_out_hidden_stations_and_removed_evses(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    eko = ("eko", "EKO")
    await _seed_station(engine, location_id="GR-NW-SHOWN", brand=eko, evses=(T2_22, CCS_150))
    await _seed_station(engine, location_id="GR-NW-HIDDEN", brand=eko)
    await _execute(engine, "UPDATE locations SET removed_at = $1 WHERE id = 'GR-NW-HIDDEN'", DAY)
    await _execute(
        engine,
        "UPDATE evses SET removed_at = $1 WHERE location_id = 'GR-NW-SHOWN' AND ocpi_uid = 'EVSE2'",
        DAY,
    )
    body = (await client.get("/v1/networks/eko")).json()
    assert body["station_count"] == 1
    assert body["evse_count"] == 1
    assert body["dc_station_count"] == 0
    assert body["max_dc_kw"] is None
    assert body["connector_count"] == 1


async def test_network_with_no_visible_station_is_all_zeroes(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-NW-GONE", brand=("electrip", "Electrip"))
    await _execute(engine, "UPDATE locations SET publish = false WHERE id = 'GR-NW-GONE'")
    r = await client.get("/v1/networks/electrip")
    assert r.status_code == 200
    assert r.json() == {
        "slug": "electrip",
        "display_name": "Electrip",
        "station_count": 0,
        "evse_count": 0,
        "evses_by_effective_status": {},
        "dc_station_count": 0,
        "max_dc_kw": None,
        "sockets": [],
        "connector_count": 0,
        "connectors_with_tariff": 0,
    }


async def test_network_station_count_matches_the_networks_list(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    nrg = ("nrg", "nrg")
    await _seed_station(engine, location_id="GR-NW-L1", brand=nrg)
    await _seed_station(engine, location_id="GR-NW-L2", brand=nrg, evses=())
    listed = {n["slug"]: n for n in (await client.get("/v1/networks")).json()["items"]}
    detail = (await client.get("/v1/networks/nrg")).json()
    assert detail["station_count"] == listed["nrg"]["station_count"] == 2


async def test_unknown_network_is_404_problem_json(client: AsyncClient) -> None:
    r = await client.get("/v1/networks/no-such-network")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    body = r.json()
    assert body["code"] == "not_found"
    # The handler's own 404, not the router's one for a path it does not know.
    assert body["title"] == "Network not found"
    assert body["instance"] == "/v1/networks/no-such-network"
