"""The stations router against the real schema (``make up``, Postgres on :5442).

Seeds minimal rows directly (one operator, one location, two EVSEs) rather than
through the OCPI swap pipeline -- that pipeline has its own contract tests; this one
is about what the API does with rows that are already there.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.main import create_app
from ilektron_api.stations.router import SUMMARY_CACHE
from ilektron_common.settings import Settings
from ilektron_common.staleness import ATHENS
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import (
    DATA_TABLES,
    alembic,
    make_test_settings,
    recreate_database,
    seed_doubt,
)

pytestmark = pytest.mark.integration

# The N1 rule depends on the clock (two quiet hours by day, 07:00-23:00 Athens; by night
# a change since 21:00, ADR 0031), so the app's clock is pinned (``get_now`` overridden)
# instead of read: DAY and NIGHT sit on either side of 23:00, and the suite gives the
# same result whatever hour it runs at.
DAY = datetime(2026, 12, 17, 12, 0, tzinfo=ATHENS)
NIGHT = datetime(2026, 12, 17, 23, 30, tzinfo=ATHENS)
NOW = DAY
FRESH = NOW - timedelta(minutes=5)
STALE = NOW - timedelta(hours=3)
# A closed port: every connection is refused at once.
DEAD_REDIS_URL = "redis://127.0.0.1:1/0"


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
    brand: tuple[str, str] | None = None,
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
        brand_id = None
        if brand is not None:
            slug, display_name = brand
            brand_id = await conn.fetchval(
                """
                INSERT INTO brands (slug, display_name, source) VALUES ($1, $2, 'test')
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
                $1, 'GR', 'PPC', $2, $4, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', '12345', 'GRC',
                ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography, true, false, $3
            )
            """,
            location_id,
            operator_id,
            FRESH,
            brand_id,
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


@dataclass
class FrozenClock:
    now: datetime = DAY


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock()


@asynccontextmanager
async def _running_client(
    engine: AsyncEngine, clock: FrozenClock, redis_url: str
) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_url, _env_file=None
    )
    app = create_app(settings)
    app.dependency_overrides[get_now] = lambda: clock.now
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


@pytest.fixture
async def client(
    engine: AsyncEngine, clock: FrozenClock, redis_db: str
) -> AsyncIterator[AsyncClient]:
    async with _running_client(engine, clock, redis_db) as c:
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


async def test_operator_quiet_since_before_21_00_stays_masked_at_night(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    clock.now = NIGHT
    await _seed_station(
        engine, location_id="GR-NIGHT", operator_last_change_at=NIGHT - timedelta(hours=3)
    )
    r = await client.get("/v1/stations/GR-NIGHT")
    assert r.status_code == 200
    body = r.json()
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


async def test_available_filter_leaves_out_operators_quiet_since_before_21_00_at_night(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    clock.now = NIGHT
    await _seed_station(
        engine, location_id="GR-FRESH", operator_last_change_at=NIGHT - timedelta(minutes=5)
    )
    await _seed_station(
        engine, location_id="GR-QUIET", operator_last_change_at=NIGHT - timedelta(hours=3)
    )
    r = await client.get("/v1/stations", params={"status": "available"})
    assert r.status_code == 200
    ids = {item["id"] for item in r.json()["items"]}
    assert ids == {"GR-FRESH"}


@pytest.mark.parametrize(
    ("now", "expected"),
    [(DAY, {"AVAILABLE": 1, "UNKNOWN": 1}), (NIGHT, {"AVAILABLE": 1, "UNKNOWN": 1})],
    ids=["day", "night"],
)
async def test_summary_counts_a_quiet_operator_as_unknown_by_day_and_by_night(
    engine: AsyncEngine,
    client: AsyncClient,
    clock: FrozenClock,
    now: datetime,
    expected: dict[str, int],
) -> None:
    clock.now = now
    await _seed_station(
        engine, location_id="GR-SUM-FRESH", operator_last_change_at=now - timedelta(minutes=5)
    )
    await _seed_station(
        engine, location_id="GR-SUM-QUIET", operator_last_change_at=now - timedelta(hours=3)
    )
    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    assert r.json()["evses_by_effective_status"] == expected


# ---- the summary's one-minute cache (ADR 0015) ----


async def test_summary_is_cached_for_one_minute(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    await _seed_station(engine, location_id="GR-CACHE-1", operator_last_change_at=FRESH)
    first = await client.get("/v1/stations/summary")
    assert first.status_code == 200
    assert "age" not in first.headers
    # A Decimal in the body: the cached copy has to come back serialised the same way.
    assert first.json()["most_powerful"][0]["max_dc_kw"] == "150.0"
    await _seed_station(engine, location_id="GR-CACHE-2", operator_last_change_at=FRESH)

    clock.now = DAY + timedelta(seconds=59)
    cached = await client.get("/v1/stations/summary")
    assert cached.status_code == 200
    assert cached.headers["age"] == "59"
    assert cached.content == first.content

    clock.now = DAY + timedelta(seconds=60)
    recomputed = await client.get("/v1/stations/summary")
    assert "age" not in recomputed.headers
    assert recomputed.json()["total_stations"] == 2


async def test_cached_summary_masks_a_quiet_operator_within_a_minute_of_07_00(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    # The quiet operator last changed at 22:00, after 21:00, so the night leaves it
    # unmasked until 07:00. Computed 30 s before 07:00, the summary may trail the day
    # rule by less than the cache's minute, never by more.
    computed_at = datetime(2026, 12, 18, 6, 59, 30, tzinfo=ATHENS)
    clock.now = computed_at
    await _seed_station(
        engine,
        location_id="GR-EDGE-FRESH",
        operator_last_change_at=computed_at - timedelta(minutes=5),
    )
    await _seed_station(
        engine,
        location_id="GR-EDGE-QUIET",
        operator_last_change_at=datetime(2026, 12, 17, 22, 0, tzinfo=ATHENS),
    )
    unmasked = {"AVAILABLE": 2}
    r = await client.get("/v1/stations/summary")
    assert r.json()["evses_by_effective_status"] == unmasked

    clock.now = computed_at + timedelta(seconds=59)
    r = await client.get("/v1/stations/summary")
    assert r.json()["evses_by_effective_status"] == unmasked

    clock.now = computed_at + timedelta(seconds=60)
    r = await client.get("/v1/stations/summary")
    assert r.json()["evses_by_effective_status"] == {"AVAILABLE": 1, "UNKNOWN": 1}


async def test_summary_cached_ahead_of_the_clock_is_recomputed(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    # A clock stepped back, or a second API process running behind, finds an entry from
    # its future: how old that entry is cannot be known, and Age cannot be negative.
    await _seed_station(engine, location_id="GR-CACHE-1", operator_last_change_at=FRESH)
    await client.get("/v1/stations/summary")
    await _seed_station(engine, location_id="GR-CACHE-2", operator_last_change_at=FRESH)
    assert (await client.get("/v1/stations/summary")).headers["age"] == "0"

    clock.now = DAY - timedelta(seconds=1)
    r = await client.get("/v1/stations/summary")
    assert "age" not in r.headers
    assert r.json()["total_stations"] == 2


async def test_summary_replaces_an_unreadable_cache_entry(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock, redis_db: str
) -> None:
    await _seed_station(engine, location_id="GR-CACHE-1", operator_last_change_at=FRESH)
    redis = Redis.from_url(redis_db)
    await redis.set(SUMMARY_CACHE.key, "written by an older release")
    await redis.aclose()

    r = await client.get("/v1/stations/summary")
    assert r.status_code == 200
    assert r.json()["total_stations"] == 1

    clock.now = DAY + timedelta(seconds=1)
    assert (await client.get("/v1/stations/summary")).headers["age"] == "1"


async def test_summary_is_served_while_redis_is_down(
    engine: AsyncEngine, clock: FrozenClock
) -> None:
    await _seed_station(engine, location_id="GR-CACHE-1", operator_last_change_at=FRESH)
    async with _running_client(engine, clock, DEAD_REDIS_URL) as c:
        r = await c.get("/v1/stations/summary")
    assert r.status_code == 200
    assert r.json()["total_stations"] == 1


async def test_station_with_a_brand_shows_its_display_name(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(
        engine,
        location_id="GR-BRANDED",
        operator_last_change_at=FRESH,
        brand=("dei-blue", "DEI Blue"),
    )
    r = await client.get("/v1/stations/GR-BRANDED")
    assert r.status_code == 200
    assert r.json()["brand"] == "DEI Blue"


async def test_station_without_a_brand_shows_null_not_the_operator_name(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # ADR 0012: an operator brands.yaml doesn't mention must never fall back to the
    # raw operator name -- brand stays null, same as if brand resolution never ran.
    await _seed_station(engine, location_id="GR-UNBRANDED", operator_last_change_at=FRESH)
    r = await client.get("/v1/stations/GR-UNBRANDED")
    assert r.status_code == 200
    assert r.json()["brand"] is None


async def test_geo_returns_a_compact_feature_per_station(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(
        engine,
        location_id="GR-GEO-1",
        operator_last_change_at=FRESH,
        brand=("dei-blue", "DEI Blue"),
    )
    r = await client.get("/v1/stations/geo")
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "FeatureCollection"
    feature = next(f for f in body["features"] if f["properties"]["id"] == "GR-GEO-1")
    assert feature["type"] == "Feature"
    assert feature["geometry"]["type"] == "Point"
    assert [float(c) for c in feature["geometry"]["coordinates"]] == [
        pytest.approx(23.73),
        pytest.approx(37.98),
    ]
    assert feature["properties"]["brand"] == "DEI Blue"
    # No evse/connector payload at all -- the whole point of this endpoint.
    assert "evses" not in feature["properties"]


async def test_geo_bbox_filters_out_stations_outside_it(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-GEO-IN", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-GEO-OUT", operator_last_change_at=FRESH)
    async with driver_connection(engine) as conn:
        # Same seed helper puts every station at (23.73, 37.98); move one far away so a
        # tight bbox around the seed point excludes it.
        await conn.execute(
            "UPDATE locations SET geom = ST_SetSRID(ST_MakePoint(21.0, 39.0), 4326)::geography"
            " WHERE id = 'GR-GEO-OUT'"
        )

    r = await client.get("/v1/stations/geo", params={"bbox": "23.5,37.8,24.0,38.1"})
    assert r.status_code == 200
    ids = {f["properties"]["id"] for f in r.json()["features"]}
    assert ids == {"GR-GEO-IN"}


async def test_geo_rejects_a_malformed_bbox(client: AsyncClient) -> None:
    r = await client.get("/v1/stations/geo", params={"bbox": "not,a,bbox"})
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_bbox"


async def test_geo_etag_matches_on_an_unchanged_body(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-GEO-ETAG", operator_last_change_at=FRESH)
    first = await client.get("/v1/stations/geo")
    etag = first.headers["etag"]
    assert etag

    second = await client.get("/v1/stations/geo", headers={"if-none-match": etag})
    assert second.status_code == 304
    assert second.content == b""
    assert second.headers["etag"] == etag


async def test_geo_etag_changes_when_a_station_is_added(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-GEO-BEFORE", operator_last_change_at=FRESH)
    before_etag = (await client.get("/v1/stations/geo")).headers["etag"]

    await _seed_station(engine, location_id="GR-GEO-AFTER", operator_last_change_at=FRESH)
    after = await client.get("/v1/stations/geo", headers={"if-none-match": before_etag})
    assert after.status_code == 200
    assert after.headers["etag"] != before_etag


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


async def _move(engine: AsyncEngine, location_id: str, lon: float, lat: float) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute(
            "UPDATE locations SET geom = ST_SetSRID(ST_MakePoint($2, $3), 4326)::geography"
            " WHERE id = $1",
            location_id,
            lon,
            lat,
        )


# The seed point, and a point 12,300 m east of it (PostGIS, on the spheroid).
SEED = "23.73,37.98"
EAST_12KM = (23.87, 37.98)


async def test_list_near_keeps_the_stations_within_ten_km_by_default(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-NEAR-HERE", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-NEAR-EAST", operator_last_change_at=FRESH)
    await _move(engine, "GR-NEAR-EAST", *EAST_12KM)

    r = await client.get("/v1/stations", params={"near": SEED})
    assert r.status_code == 200
    assert [s["id"] for s in r.json()["items"]] == ["GR-NEAR-HERE"]


async def test_list_near_takes_a_radius(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed_station(engine, location_id="GR-NEAR-HERE", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-NEAR-EAST", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-NEAR-FAR", operator_last_change_at=FRESH)
    await _move(engine, "GR-NEAR-EAST", *EAST_12KM)
    await _move(engine, "GR-NEAR-FAR", 21.0, 39.0)

    r = await client.get("/v1/stations", params={"near": SEED, "radius_km": 15})
    assert r.status_code == 200
    assert {s["id"] for s in r.json()["items"]} == {"GR-NEAR-HERE", "GR-NEAR-EAST"}


async def test_list_near_pages_with_the_cursor(engine: AsyncEngine, client: AsyncClient) -> None:
    # Same last_updated everywhere, so the order is by id, descending: the far stations
    # sit between the near ones and a filter applied after paging would show.
    for i in range(1, 6):
        await _seed_station(engine, location_id=f"GR-NP-{i}", operator_last_change_at=FRESH)
    await _move(engine, "GR-NP-2", 21.0, 39.0)
    await _move(engine, "GR-NP-4", 21.0, 39.0)

    first = await client.get("/v1/stations", params={"near": SEED, "limit": 2})
    assert first.status_code == 200
    first_body = first.json()
    assert [s["id"] for s in first_body["items"]] == ["GR-NP-5", "GR-NP-3"]
    assert first_body["next_cursor"] is not None

    second = await client.get(
        "/v1/stations",
        params={"near": SEED, "limit": 2, "cursor": first_body["next_cursor"]},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert [s["id"] for s in second_body["items"]] == ["GR-NP-1"]
    assert second_body["next_cursor"] is None


async def test_list_bbox_keeps_the_stations_inside_it(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _seed_station(engine, location_id="GR-BOX-IN", operator_last_change_at=FRESH)
    await _seed_station(engine, location_id="GR-BOX-OUT", operator_last_change_at=FRESH)
    await _move(engine, "GR-BOX-OUT", 21.0, 39.0)

    r = await client.get("/v1/stations", params={"bbox": "23.5,37.8,24.0,38.1"})
    assert r.status_code == 200
    assert [s["id"] for s in r.json()["items"]] == ["GR-BOX-IN"]


async def test_list_rejects_a_malformed_bbox(client: AsyncClient) -> None:
    r = await client.get("/v1/stations", params={"bbox": "24.0,37.8,23.5,38.1"})
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_bbox"


@pytest.mark.parametrize(
    "near",
    [
        "23.73",  # one number
        "23.73,37.98,0",  # three
        "a,b",
        "",
        "nan,37.98",
        "23.73,inf",
        "37.98,23.73",  # lat,lon: the longitude falls outside Greece
        "23.73,43.0",  # north of Greece
        "18.9,37.98",  # west of it
    ],
)
async def test_list_rejects_a_near_that_is_not_lon_lat_in_greece(
    client: AsyncClient, near: str
) -> None:
    r = await client.get("/v1/stations", params={"near": near})
    assert r.status_code == 400
    body = r.json()
    assert body["code"] == "invalid_near"
    assert body["instance"] == "/v1/stations"


async def test_list_takes_near_or_bbox_not_both(client: AsyncClient) -> None:
    r = await client.get("/v1/stations", params={"near": SEED, "bbox": "23.5,37.8,24.0,38.1"})
    assert r.status_code == 400
    assert r.json()["code"] == "near_and_bbox"


async def test_list_refuses_a_radius_without_near(client: AsyncClient) -> None:
    r = await client.get("/v1/stations", params={"radius_km": 15})
    assert r.status_code == 400
    assert r.json()["code"] == "radius_without_near"


@pytest.mark.parametrize("radius_km", ["0", "51", "2.5"])
async def test_list_radius_is_a_whole_number_of_km_up_to_fifty(
    client: AsyncClient, radius_km: str
) -> None:
    r = await client.get("/v1/stations", params={"near": SEED, "radius_km": radius_km})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_failed"


async def test_a_hand_checked_doubt_is_on_the_list_and_the_station_page(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # ADR 0033: a position doubt wins over an address doubt; a resolved one is gone.
    for n in (1, 2, 3, 4):
        await _seed_station(engine, location_id=f"GR-TEST-{n}", operator_last_change_at=FRESH)
    await seed_doubt(engine, "GR-TEST-1", "position_doubt")
    await seed_doubt(engine, "GR-TEST-1", "address_doubt")
    await seed_doubt(engine, "GR-TEST-2", "address_doubt")
    await seed_doubt(engine, "GR-TEST-3", "position_doubt", resolved=True)
    await seed_doubt(engine, "GR-TEST-4", "vat_on_energy")

    r = await client.get("/v1/stations")
    assert r.status_code == 200
    assert {s["id"]: s["doubt"] for s in r.json()["items"]} == {
        "GR-TEST-1": "position",
        "GR-TEST-2": "address",
        "GR-TEST-3": None,
        "GR-TEST-4": None,
    }
    for station_id, doubt in (("GR-TEST-1", "position"), ("GR-TEST-3", None)):
        r = await client.get(f"/v1/stations/{station_id}")
        assert r.status_code == 200
        assert r.json()["doubt"] == doubt
