# ruff: noqa: RUF001
"""How many SQL statements each operation sends to Postgres (Φ3-T8), against the real
schema (``make up``, Postgres on :5442, Redis db 15).

Every operation in the OpenAPI document has its probes declared in ``_probes``: a
request, the status it gets and the statements it may run. A new route fails
``test_each_operation_runs_its_declared_statements`` until it is given some.

The count is every statement the app's own engine executes during the request
(``before_cursor_execute``). BEGIN, COMMIT and ROLLBACK go through asyncpg's
transaction API and the pool's pre-ping through the dialect, so neither is counted.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, QueryParams
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.domain.fit.route import Step
from ilektron_api.domain.ranking.rank import Leg
from ilektron_api.enquiries import form_token
from ilektron_api.itineraries.router import get_route_router
from ilektron_api.main import create_app
from ilektron_api.ranking.roads import Place, RoadsUnavailable
from ilektron_api.ranking.router import get_road_router
from ilektron_api.stations.cursor import encode_cursor, encode_history_cursor
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

# Real time, because the migration creates status_events partitions around today.
NOW = datetime.now(UTC).replace(microsecond=0)
FRESH = NOW - timedelta(minutes=5)

STATION = "GR-QC-1"  # two EVSEs, a brand, tariffs and status events
OTHER = "GR-QC-2"  # one EVSE, no brand, so /v1/stations has a second page
UNKNOWN = "GR-QC-NONE"
NETWORK = ("qc-net", "Δίκτυο δοκιμής")
VEHICLE = "00000000-0000-4000-8000-00000000000a"
NO_VEHICLE = "00000000-0000-4000-8000-00000000000b"
POINT = "her-airport"  # near both stations
NEAR = "25.17396,35.33707"  # the point, as lon,lat
ROADS_DOWN_AT = Place(lat=35.34, lon=25.14)  # 1 km from both stations


class Roads:
    """OSRM's stand-in: 10 minutes and 8 km to every station, from anywhere but
    ROADS_DOWN_AT, where it is down."""

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        if origin == ROADS_DOWN_AT:
            raise RoadsUnavailable("1 of 1 tables failed")
        return {key: Leg(seconds=600, metres=8000) for key in stops}

    async def legs_to(self, end: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        return {key: Leg(seconds=600, metres=8000) for key in stops}

    async def route(self, start: Place, end: Place) -> list[Step]:
        """100 km on one step, from anywhere but ROADS_DOWN_AT."""
        if start == ROADS_DOWN_AT:
            raise RoadsUnavailable("no answer (ConnectError)")
        line = ((start.lon, start.lat), (end.lon, end.lat))
        return [Step(mode="driving", metres=100_000, seconds=4_000, coordinates=line)]


@dataclass(frozen=True)
class Probe:
    """One request, and the status and number of SQL statements it is allowed."""

    url: str
    status: int
    statements: int
    params: dict[str, Any] | QueryParams | None = None
    json: dict[str, Any] | None = None


def _probes(connector_id: int, token: str) -> dict[str, list[Probe]]:
    station = f"/v1/stations/{STATION}"
    unknown = f"/v1/stations/{UNKNOWN}"
    rank = {"vehicle_id": VEHICLE, "lat": 35.33707, "lon": 25.17396, "soc_from": 20, "soc_to": 80}
    plan = {"vehicle_id": VEHICLE, "point": POINT, "soc_from": 20, "soc_to": 80}
    # 50 kWh at 16 kWh/100 km: 100 km fit from 90 %, not from 20 %.
    fit = {
        "vehicle_id": VEHICLE,
        "origin": {"lat": 35.33707, "lon": 25.17396},
        "destination": {"lat": 35.2, "lon": 25.3},
        "soc_from": 90,
    }
    down = {"lat": ROADS_DOWN_AT.lat, "lon": ROADS_DOWN_AT.lon}
    return {
        "GET /healthz": [Probe("/healthz", 200, 0)],
        "GET /readyz": [Probe("/readyz", 200, 1)],
        "GET /v1/stations": [
            Probe("/v1/stations", 200, 1),
            Probe("/v1/stations", 200, 1, params={"limit": 1, "status": "available"}),
            Probe(
                "/v1/stations",
                200,
                1,
                params={"limit": 1, "cursor": encode_cursor(NOW, STATION)},  # page two: OTHER
            ),
            Probe("/v1/stations", 400, 0, params={"cursor": "not-a-cursor"}),
            Probe("/v1/stations", 200, 1, params={"near": NEAR}),
            Probe("/v1/stations", 200, 1, params={"near": NEAR, "radius_km": 2}),
            Probe("/v1/stations", 200, 1, params={"bbox": "25.0,35.2,25.3,35.4"}),
            Probe("/v1/stations", 400, 0, params={"near": "35.33707,25.17396"}),  # lat,lon
            Probe("/v1/stations", 400, 0, params={"near": NEAR, "bbox": "25.0,35.2,25.3,35.4"}),
            Probe("/v1/stations", 400, 0, params={"radius_km": 2}),
        ],
        # Computed on the first request, then served from Redis for a minute.
        "GET /v1/stations/summary": [
            Probe("/v1/stations/summary", 200, 1),
            Probe("/v1/stations/summary", 200, 0),
        ],
        "GET /v1/stations/geo": [Probe("/v1/stations/geo", 200, 1)],
        # One statement for the vehicle, the stations, their connectors and tariffs;
        # the roads come from OSRM (Roads here), after the session is closed.
        "POST /v1/stations/rank": [
            Probe("/v1/stations/rank", 200, 1, json=rank),
            Probe("/v1/stations/rank", 404, 1, json={**rank, "vehicle_id": NO_VEHICLE}),
            Probe(
                "/v1/stations/rank",
                503,
                1,
                json={**rank, "lat": ROADS_DOWN_AT.lat, "lon": ROADS_DOWN_AT.lon},
            ),
            Probe("/v1/stations/rank", 422, 0, json={**rank, "soc_to": 10}),
        ],
        "GET /v1/stations/{station_id}": [Probe(station, 200, 1), Probe(unknown, 404, 1)],
        "GET /v1/stations/{station_id}/tariffs": [
            Probe(f"{station}/tariffs", 200, 1),
            Probe(f"/v1/stations/{OTHER}/tariffs", 200, 1),  # a station with none
            Probe(f"{unknown}/tariffs", 404, 1),
        ],
        "GET /v1/stations/{station_id}/history": [
            Probe(f"{station}/history", 200, 1),
            Probe(
                f"{station}/history",
                200,
                1,
                params={"limit": 1, "cursor": encode_history_cursor(NOW, 1 << 30)},
            ),
            Probe(f"/v1/stations/{OTHER}/history", 200, 1),  # a station with none
            Probe(f"{unknown}/history", 404, 1),
        ],
        "GET /v1/status": [
            Probe("/v1/status", 200, 1, params=QueryParams([("ids", STATION), ("ids", UNKNOWN)]))
        ],
        "POST /v1/cost/estimate": [
            Probe(
                "/v1/cost/estimate",
                200,
                1,
                json={
                    "connector_id": connector_id,
                    "kwh": "20",
                    "minutes": 30,
                    "start_at": NOW.isoformat(),
                },
            )
        ],
        "GET /v1/networks": [Probe("/v1/networks", 200, 1)],
        "GET /v1/networks/{slug}": [
            Probe(f"/v1/networks/{NETWORK[0]}", 200, 1),
            Probe("/v1/networks/no-such-network", 404, 1),
        ],
        "GET /v1/search": [Probe("/v1/search", 200, 1, params={"q": "ηρακλειο"})],
        "GET /v1/vehicles": [
            Probe(
                "/v1/vehicles", 200, 1, params=QueryParams([("ids", VEHICLE), ("ids", NO_VEHICLE)])
            ),
            Probe("/v1/vehicles", 200, 1, params={"query": "test car"}),
            Probe("/v1/vehicles", 422, 0),  # neither query nor ids
        ],
        "GET /v1/vehicles/{vehicle_id}": [
            Probe(f"/v1/vehicles/{VEHICLE}", 200, 1),
            Probe(f"/v1/vehicles/{NO_VEHICLE}", 404, 1),
            Probe("/v1/vehicles/not-a-uuid", 422, 0),
        ],
        # The list is cached for a minute per radius, as the summary is.
        "GET /v1/handover/points": [
            Probe("/v1/handover/points", 200, 1),
            Probe("/v1/handover/points", 200, 0),
            Probe("/v1/handover/points", 200, 1, params={"radius_km": 20}),
            Probe("/v1/handover/points", 422, 0, params={"radius_km": 0}),
        ],
        "GET /v1/handover/points/{point_id}": [
            Probe(f"/v1/handover/points/{POINT}", 200, 1),
            Probe("/v1/handover/points/kos-airport", 404, 1),
            Probe("/v1/handover/points/KOS", 422, 0),
        ],
        # The rank's one statement, with the point read in it: the vehicle is checked
        # before the point, and both before the roads are asked.
        "POST /v1/handover/plan": [
            Probe("/v1/handover/plan", 200, 1, json=plan),
            Probe("/v1/handover/plan", 200, 1, json=rank),  # the rank's body is a plan's too
            Probe("/v1/handover/plan", 404, 1, json={**plan, "point": "kos-airport"}),
            Probe("/v1/handover/plan", 404, 1, json={**plan, "vehicle_id": NO_VEHICLE}),
            Probe(
                "/v1/handover/plan",
                503,
                1,
                json={**rank, "lat": ROADS_DOWN_AT.lat, "lon": ROADS_DOWN_AT.lon},
            ),
            Probe("/v1/handover/plan", 422, 0, json={**plan, "lat": 35.33707}),
        ],
        # The vehicle, then the route; a fit short of energy adds the rank's one statement.
        "POST /v1/itineraries/fit": [
            Probe("/v1/itineraries/fit", 200, 1, json=fit),
            Probe("/v1/itineraries/fit", 200, 2, json={**fit, "soc_from": 20}),
            Probe("/v1/itineraries/fit", 404, 1, json={**fit, "vehicle_id": NO_VEHICLE}),
            Probe("/v1/itineraries/fit", 503, 1, json={**fit, "origin": down}),
            Probe("/v1/itineraries/fit", 422, 0, json={**fit, "soc_from": 10}),
            Probe("/v1/itineraries/fit", 422, 0, json={**fit, "margin": 5}),
        ],
        "GET /v1/sync/status": [Probe("/v1/sync/status", 200, 1)],
        "GET /v1/sources": [Probe("/v1/sources", 200, 0)],
        "GET /v1/meta": [Probe("/v1/meta", 200, 1)],
        # The token is an HMAC over the time; nothing is read or written.
        "GET /v1/enquiries/token": [Probe("/v1/enquiries/token", 200, 0)],
        # The token is spent in Redis; the enquiry is the one INSERT.
        "POST /v1/enquiries": [
            Probe(
                "/v1/enquiries",
                204,
                1,
                json={
                    "name": "Μαρία Κ.",
                    "email": "ops@example.gr",
                    "locale": "el",
                    "consent": True,
                    "consent_version": "2026-12-23",
                    "form_token": token,
                },
            )
        ],
    }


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


async def _seed(engine: AsyncEngine) -> int:
    """Both stations, their EVSEs and connectors, two tariffs on STATION's DC connector,
    four status events, a run of each feed, one vehicle and one handover point. Returns
    that connector's id."""
    async with driver_connection(engine) as conn:
        await conn.execute(
            "INSERT INTO handover_points (slug, position, name_el, name_en, kind, geom, source)"
            " VALUES ($1, 0, 'Αεροδρόμιο Ηρακλείου', 'Heraklion Airport', 'airport',"
            " ST_SetSRID(ST_MakePoint(25.17396, 35.33707), 4326)::geography,"
            " 'https://www.openstreetmap.org/way/6121472')",
            POINT,
        )
        await conn.execute(
            "INSERT INTO vehicles (id, brand, model, usable_kwh, consumption_kwh_100km, obc_kw,"
            " ac_phases, ac_ports, source, source_url) VALUES ($1, 'Test', 'Car', 50, 16, 11, 3,"
            " '{type2}', 'extra', 'https://example.org')",
            uuid.UUID(VEHICLE),
        )
        brand_id = await conn.fetchval(
            "INSERT INTO brands (slug, display_name, source) VALUES ($1, $2, 'test') RETURNING id",
            *NETWORK,
        )
        sync_run_id = await conn.fetchval(
            """
            INSERT INTO sync_runs (feed, started_at, finished_at, outcome, duration_ms)
            VALUES ('static', $1, $1, 'ok', 100), ('dynamic', $1, $1, 'ok', 10)
            RETURNING id
            """,
            FRESH,
        )
        connectors: list[int] = []
        for location_id, brand, sockets in (
            (
                STATION,
                brand_id,
                (("DC", 150.0, "IEC_62196_T2_COMBO"), ("AC_3_PHASE", 22.0, "IEC_62196_T2")),
            ),
            (OTHER, None, (("AC_3_PHASE", 22.0, "IEC_62196_T2"),)),
        ):
            operator_id = await conn.fetchval(
                "INSERT INTO operators (country_code, party_id, name_raw)"
                " VALUES ('GR', 'PPC', $1) RETURNING id",
                f"Test operator for {location_id}",
            )
            await conn.execute(
                "INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)"
                " VALUES ($1, $2, $3)",
                operator_id,
                FRESH,
                NOW,
            )
            await conn.execute(
                """
                INSERT INTO locations (
                    id, country_code, party_id, operator_id, brand_id, name, address, city,
                    postal_code, country, geom, publish, is_test, last_updated
                ) VALUES (
                    $1, 'GR', 'PPC', $2, $3, 'Σταθμός δοκιμής', 'Λεωφόρος Κνωσού 1',
                    'Ηράκλειο', '71306', 'GRC',
                    ST_SetSRID(ST_MakePoint(25.14, 35.33), 4326)::geography, true, false, $4
                )
                """,
                location_id,
                operator_id,
                brand,
                FRESH if location_id == OTHER else NOW,
            )
            for i, (power_type, kw, standard) in enumerate(sockets):
                evse_id = await conn.fetchval(
                    "INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated)"
                    " VALUES ($1, $2, 'AVAILABLE', $3, $3) RETURNING id",
                    location_id,
                    f"EVSE{i + 1}",
                    FRESH,
                )
                connectors.append(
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
                if location_id == STATION:
                    for minutes in range(i + 1, i + 3):
                        await conn.execute(
                            """
                            INSERT INTO status_events (evse_id, observed_at, status,
                                previous_status, source_last_updated, sync_run_id)
                            VALUES ($1, $2, 'AVAILABLE', 'CHARGING', $2, $3)
                            """,
                            evse_id,
                            NOW - timedelta(minutes=minutes),
                            sync_run_id,
                        )
        dc_connector = connectors[0]
        for position, price in enumerate(("0.40", "0.50")):
            elements = [{"price_components": [{"type": "ENERGY", "price": price, "vat": "6"}]}]
            tariff_id = await conn.fetchval(
                "INSERT INTO tariffs (content_hash, currency, type, elements, raw)"
                " VALUES ($1, 'EUR', 'REGULAR', $2, '{}') RETURNING id",
                f"qc-{position}",
                json.dumps(elements),
            )
            await conn.execute(
                "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                " VALUES ($1, $2, $3)",
                dc_connector,
                position,
                tariff_id,
            )
        return dc_connector


@pytest.fixture
async def app(migrated_db: Settings, engine: AsyncEngine, redis_db: str) -> AsyncIterator[FastAPI]:
    application = create_app(migrated_db.model_copy(update={"redis_url": redis_db}))
    application.dependency_overrides[get_now] = lambda: NOW
    application.dependency_overrides[get_road_router] = Roads
    application.dependency_overrides[get_route_router] = Roads
    async with application.router.lifespan_context(application):
        yield application


@contextmanager
def _statements(engine: AsyncEngine) -> Iterator[list[str]]:
    """Collects every statement ``engine`` executes inside the block."""
    sent: list[str] = []

    def record(*args: Any) -> None:
        sent.append(args[2])  # (conn, cursor, statement, parameters, context, executemany)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)


async def test_each_operation_runs_its_declared_statements(
    app: FastAPI, engine: AsyncEngine
) -> None:
    connector_id = await _seed(engine)
    probes = _probes(
        connector_id, form_token.issue(app.state.form_token_key, NOW - timedelta(seconds=10))
    )
    operations = [
        f"{method.upper()} {path}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    ]
    assert sorted(operations) == sorted(probes)

    # Handlers get their sessions from the sessionmaker, /readyz connects through
    # app.state.engine: one engine, so one listener sees both.
    app_engine = app.state.engine
    assert app.state.sessionmaker.kw["bind"] is app_engine
    measured: dict[str, list[tuple[int, int]]] = {}
    transport = ASGITransport(app=app, client=("198.51.100.8", 123))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for operation, requests in probes.items():
            method = operation.split()[0]
            measured[operation] = []
            for probe in requests:
                with _statements(app_engine) as sent:
                    r = await client.request(
                        method, probe.url, params=probe.params, json=probe.json
                    )
                measured[operation].append((r.status_code, len(sent)))
    assert measured == {
        operation: [(probe.status, probe.statements) for probe in requests]
        for operation, requests in probes.items()
    }
