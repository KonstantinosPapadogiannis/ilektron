"""``GET /v1/handover/points`` and ``/{point_id}`` (Φ4-T2, ADR 0025) against the real
schema (``make up``, Postgres on :5442, Redis db 15). The points are seeded by hand here;
the worker's load of ``config/handover_points.yaml`` is covered by its own tests.

Every station sits due north of Syntagma, at a distance chosen well away from the radii
the tests ask for: one degree of latitude there is 110.996 km on WGS84.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.main import create_app
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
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

DAY = datetime(2026, 12, 17, 12, 0, tzinfo=ATHENS)
FRESH = DAY - timedelta(minutes=5)
KM_PER_DEGREE_LAT = 110.996

# (slug, name_el, name_en, kind, lat, lon, source), in the board's order.
POINTS = [
    ("syntagma", "Σύνταγμα", "Syntagma", "city", 37.9755, 23.73567,
     "https://www.openstreetmap.org/node/5374534510"),
    ("ath-airport", "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»", "Athens International Airport",
     "airport", 37.93605, 23.94718, "https://www.openstreetmap.org/way/327797564"),
    ("rho-airport", "Αεροδρόμιο Ρόδου", "Rhodes Airport", "airport", 36.40259, 28.09103,
     "https://www.openstreetmap.org/way/64502243"),
]  # fmt: skip
SYNTAGMA_LAT, SYNTAGMA_LON = 37.9755, 23.73567


@dataclass(frozen=True)
class Plug:
    power_type: str
    kw: float | None
    standard: str = "IEC_62196_T2_COMBO"
    removed: bool = False


AC_22 = Plug("AC", 22.0, "IEC_62196_T2")
DC_50 = Plug("DC", 50.0)
DC_47 = Plug("DC", 47.0, "IEC_62196_T2")  # the registry's four Type 2 DC cables
DC_UNKNOWN = Plug("DC", None)


@dataclass
class FrozenClock:
    now: datetime = DAY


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
        await conn.executemany(
            "INSERT INTO handover_points (slug, position, name_el, name_en, kind, geom, source)"
            " VALUES ($1, $2, $3, $4, $5, ST_SetSRID(ST_MakePoint($7, $6), 4326)::geography,"
            " $8)",
            [(s, i, el, en, k, lat, lon, src) for i, (s, el, en, k, lat, lon, src) in
             enumerate(POINTS)],
        )  # fmt: skip
        await conn.execute(
            "INSERT INTO operators (country_code, party_id, name_raw) VALUES ('GR', 'PPC', 'T')"
        )
    yield eng
    await eng.dispose()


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


async def _station(
    engine: AsyncEngine,
    location_id: str,
    km_north: float,
    *evses: list[Plug],
    publish: bool = True,
    is_test: bool = False,
    removed: bool = False,
    evse_removed: bool = False,
) -> None:
    """A location ``km_north`` of Syntagma with one EVSE per list of plugs."""
    async with driver_connection(engine) as conn:
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city, country, geom,
                publish, is_test, last_updated, removed_at
            ) VALUES (
                $1, 'GR', 'PPC', 1, 'Σταθμός δοκιμής', 'Οδός 1', 'Αθήνα', 'GRC',
                ST_SetSRID(ST_MakePoint($3, $2), 4326)::geography, $4, $5, $6, $7
            )
            """,
            location_id,
            SYNTAGMA_LAT + km_north / KM_PER_DEGREE_LAT,
            SYNTAGMA_LON,
            publish,
            is_test,
            FRESH,
            FRESH if removed else None,
        )
        for n, plugs in enumerate(evses):
            evse_id = await conn.fetchval(
                "INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated,"
                " removed_at) VALUES ($1, $2, 'AVAILABLE', $3, $3, $4) RETURNING id",
                location_id,
                f"EVSE{n}",
                FRESH,
                FRESH if evse_removed else None,
            )
            await conn.executemany(
                "INSERT INTO connectors (evse_id, ocpi_id, standard, format, power_type,"
                " max_voltage, max_amperage, kw, last_updated, removed_at)"
                " VALUES ($1, $2, $3, 'CABLE', $4, 400, 32, $5, $6, $7)",
                [
                    (evse_id, str(i), p.standard, p.power_type, p.kw, FRESH,
                     FRESH if p.removed else None)
                    for i, p in enumerate(plugs)
                ],
            )  # fmt: skip


async def _points(client: AsyncClient, **params: Any) -> list[dict[str, Any]]:
    r = await client.get("/v1/handover/points", params=params)
    assert r.status_code == 200, r.text
    body: list[dict[str, Any]] = r.json()
    return body


def _counts(point: dict[str, Any]) -> tuple[int, int, int]:
    return point["stations"], point["dc_stations"], point["dc_50kw_plus"]


async def _problem(client: AsyncClient, url: str, status: int, **params: Any) -> dict[str, Any]:
    r = await client.get(url, params=params)
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    body: dict[str, Any] = r.json()
    return body


# --- the list -------------------------------------------------------------------------


async def test_points_come_in_the_files_order_with_their_place_and_source(
    client: AsyncClient,
) -> None:
    points = await _points(client)
    assert [p["id"] for p in points] == ["syntagma", "ath-airport", "rho-airport"]
    assert points[1] == {
        "id": "ath-airport",
        "name": "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
        "name_en": "Athens International Airport",
        "kind": "airport",
        "lat": 37.93605,
        "lon": 23.94718,
        "source": "https://www.openstreetmap.org/way/327797564",
        "stations": 0,
        "dc_stations": 0,
        "dc_50kw_plus": 0,
    }


async def test_a_point_counts_its_stations_their_dc_and_their_50_kw(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _station(engine, "GR-AC", 1.0, [AC_22])
    await _station(engine, "GR-DC50", 2.0, [AC_22, DC_50])
    await _station(engine, "GR-DC47", 3.0, [DC_47])
    # DC of a power the registry does not give: DC, but not counted as 50 kW or more.
    await _station(engine, "GR-DC-NULL", 4.0, [DC_UNKNOWN])
    # Two EVSEs are still one station.
    await _station(engine, "GR-TWO", 5.0, [DC_50], [DC_50])
    syntagma = (await _points(client))[0]
    assert _counts(syntagma) == (5, 4, 2)


async def test_only_visible_locations_with_a_live_evse_count(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _station(engine, "GR-HIDDEN", 1.0, [DC_50], publish=False)
    await _station(engine, "GR-TEST", 1.0, [DC_50], is_test=True)
    await _station(engine, "GR-GONE", 1.0, [DC_50], removed=True)
    await _station(engine, "GR-NO-EVSE", 1.0, [DC_50], evse_removed=True)
    await _station(engine, "GR-NO-PLUGS", 1.0)
    # A removed DC connector leaves an AC station.
    await _station(engine, "GR-AC-LEFT", 1.0, [AC_22, Plug("DC", 150.0, removed=True)])
    syntagma = (await _points(client))[0]
    assert _counts(syntagma) == (1, 0, 0)


async def test_a_station_whose_point_is_in_doubt_is_not_counted(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # Its pin is not where the station is (ADR 0033); an address doubt still counts.
    await _station(engine, "GR-POSITION", 1.0, [DC_50])
    await _station(engine, "GR-ADDRESS", 2.0, [DC_50])
    await _station(engine, "GR-CLEARED", 3.0, [AC_22])
    await seed_doubt(engine, "GR-POSITION", "position_doubt")
    await seed_doubt(engine, "GR-ADDRESS", "address_doubt")
    await seed_doubt(engine, "GR-CLEARED", "position_doubt", resolved=True)
    syntagma = (await _points(client))[0]
    assert _counts(syntagma) == (2, 1, 1)


async def test_the_radius_decides_which_stations_count(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _station(engine, "GR-2KM", 2.0, [DC_50])
    await _station(engine, "GR-9KM", 9.0, [AC_22])
    await _station(engine, "GR-12KM", 12.0, [DC_50])
    assert _counts((await _points(client))[0]) == (2, 1, 1)  # 10 km unless asked
    assert _counts((await _points(client, radius_km=5))[0]) == (1, 1, 1)
    assert _counts((await _points(client, radius_km=15))[0]) == (3, 2, 2)
    assert _counts((await _points(client, radius_km=1))[0]) == (0, 0, 0)


@pytest.mark.parametrize("radius_km", ["0", "51", "-3", "2.5", "ten", ""])
async def test_a_bad_radius_is_validation_failed(client: AsyncClient, radius_km: str) -> None:
    body = await _problem(client, "/v1/handover/points", 422, radius_km=radius_km)
    assert body["code"] == "validation_failed"


# --- one point ------------------------------------------------------------------------


async def test_one_point_is_the_same_as_in_the_list(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _station(engine, "GR-2KM", 2.0, [DC_50])
    await _station(engine, "GR-12KM", 12.0, [AC_22])
    for params in ({}, {"radius_km": 15}):
        r = await client.get("/v1/handover/points/syntagma", params=params)
        assert r.status_code == 200, r.text
        assert r.json() == (await _points(client, **params))[0]


async def test_an_unknown_point_is_404_problem_json(client: AsyncClient) -> None:
    body = await _problem(client, "/v1/handover/points/kos-airport", 404)
    assert (body["code"], body["title"]) == ("not_found", "Handover point not found")
    assert body["instance"] == "/v1/handover/points/kos-airport"


@pytest.mark.parametrize("point_id", ["ATH", "ath_airport", "-ath", "a" * 65])
async def test_a_point_id_that_is_not_a_slug_is_validation_failed(
    client: AsyncClient, point_id: str
) -> None:
    body = await _problem(client, f"/v1/handover/points/{point_id}", 422)
    assert body["code"] == "validation_failed"


# --- the cache ------------------------------------------------------------------------


async def test_the_list_is_computed_at_most_once_a_minute_per_radius(
    engine: AsyncEngine, client: AsyncClient, clock: FrozenClock
) -> None:
    await _station(engine, "GR-1", 2.0, [DC_50])
    first = await client.get("/v1/handover/points")
    assert "age" not in first.headers
    await _station(engine, "GR-2", 3.0, [DC_50])

    clock.now = DAY + timedelta(seconds=59)
    cached = await client.get("/v1/handover/points")
    assert cached.headers["age"] == "59"
    assert cached.content == first.content
    # Another radius is its own entry.
    other = await client.get("/v1/handover/points", params={"radius_km": 11})
    assert "age" not in other.headers
    assert _counts(other.json()[0]) == (2, 2, 2)

    clock.now = DAY + timedelta(seconds=60)
    recomputed = await client.get("/v1/handover/points")
    assert "age" not in recomputed.headers
    assert _counts(recomputed.json()[0]) == (2, 2, 2)
