# ruff: noqa: RUF003 -- Greek names and the formula, not Latin letters.
"""``POST /v1/itineraries/fit`` (Φ4-T5, M3, ADR 0028) against the real schema (``make up``,
Postgres on :5442, Redis db 15). OSRM's route and tables come from a stand-in; the
client's own tests are in test_ranking_roads.py. The stations and their helpers are
test_rank_integration.py's: every station sits due south of central Heraklion.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine
from test_rank_integration import (  # the stations, vehicles and database of the rank
    CAR,
    CONFIG_DIR,
    DAY,
    KM_PER_DEGREE_LAT,
    ORIGIN_LAT,
    ORIGIN_LON,
    FakeForecasts,
    FrozenClock,
    _Forecasts,
    _hourly,
    _station,
    clock,
    dc,
    engine,
    evse,
    flat,
    migrated_db,
)

from ilektron_api.clock import get_now
from ilektron_api.domain.fit.route import Step
from ilektron_api.domain.ranking.rank import Leg
from ilektron_api.itineraries.router import get_route_router
from ilektron_api.main import create_app
from ilektron_api.ranking.roads import Place, RoadsUnavailable
from ilektron_api.weather.config import load_weather_config
from ilektron_api.weather.service import WeatherService, get_weather
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection
from ilektron_db.testing import seed_doubt

pytestmark = pytest.mark.integration
__all__ = ["clock", "engine", "migrated_db"]  # fixtures, used by name

URL = "/v1/itineraries/fit"
GOLDEN = uuid.UUID("00000000-0000-4000-8000-0000000000d1")  # features.md §M3: 77 kWh, 17
SOUTH = (ORIGIN_LAT - 0.84, ORIGIN_LON)  # about 93 km south of the origin


def _lat(km_south: float) -> float:
    return ORIGIN_LAT - km_south / KM_PER_DEGREE_LAT


def drive(km: float, minutes: float) -> Step:
    """One driving step due south, ``km`` long on the road, along the meridian."""
    line = ((ORIGIN_LON, ORIGIN_LAT), (ORIGIN_LON, SOUTH[0]))
    return Step(mode="driving", metres=km * 1000, seconds=minutes * 60, coordinates=line)


def road(minutes: float, km: float) -> Leg:
    return Leg(seconds=minutes * 60, metres=km * 1000)


@dataclass
class FakeOsrm:
    steps: list[Step] | None = field(default_factory=lambda: [drive(250, 180)])
    ahead: dict[str, Leg] = field(default_factory=dict)
    back: dict[str, Leg] = field(default_factory=dict)
    down: bool = False
    tables_down: bool = False
    asked: list[str] = field(default_factory=list)

    async def route(self, start: Place, end: Place) -> list[Step] | None:
        self.asked.append("route")
        if self.down:
            raise RoadsUnavailable("no answer (ConnectError)")
        return self.steps

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        self.asked.append("legs")
        if self.tables_down:
            raise RoadsUnavailable("1 of 1 tables failed")
        return {key: self.ahead.get(key) for key in stops}

    async def legs_to(self, end: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        self.asked.append("legs_to")
        return {key: self.back.get(key) for key in stops}


@pytest.fixture
def osrm() -> FakeOsrm:
    return FakeOsrm()


@pytest.fixture
def forecasts() -> FakeForecasts:
    return FakeForecasts()


@pytest.fixture
async def client(
    engine: AsyncEngine,
    clock: FrozenClock,
    osrm: FakeOsrm,
    redis_db: str,
    forecasts: FakeForecasts,
) -> AsyncIterator[AsyncClient]:
    async with driver_connection(engine) as conn:
        await conn.execute(
            "INSERT INTO vehicles (id, brand, model, usable_kwh, consumption_kwh_100km,"
            " dc_curve_is_default, source, source_url) VALUES ($1, 'Test', 'Golden 77', 77, 17,"
            " false, 'open-ev-data', 'https://example.org/ev-data.json')",
            GOLDEN,
        )
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_db, _env_file=None
    )
    app = create_app(settings)
    app.dependency_overrides[get_now] = lambda: clock.now
    app.dependency_overrides[get_route_router] = lambda: osrm
    weather = WeatherService(
        _Forecasts(forecasts), load_weather_config(CONFIG_DIR / "weather.yaml")
    )
    app.dependency_overrides[get_weather] = lambda: weather
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c


def _body(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "vehicle_id": str(GOLDEN),
        "origin": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON},
        "destination": {"lat": SOUTH[0], "lon": SOUTH[1]},
        "soc_from": 90,
    }
    body.update(changes)
    return body


async def _fit(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    r = await client.post(URL, json=_body(**changes))
    assert r.status_code == 200, r.text
    answer: dict[str, Any] = r.json()
    return answer


async def _problem(client: AsyncClient, status: int, **changes: Any) -> dict[str, Any]:
    r = await client.post(URL, json=_body(**changes))
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    problem: dict[str, Any] = r.json()
    return problem


async def test_golden_fits_without_a_stop(client: AsyncClient, osrm: FakeOsrm) -> None:
    """features.md §M3: 77 kWh, 17 kWh/100 km, 250 km, margin 15 %, 90 % down to 10 %."""
    answer = await _fit(client)

    assert answer["needed_kwh"] == "48.875"
    assert answer["available_kwh"] == "61.6"
    assert answer["fits"] is True
    assert answer["shortfall_kwh"] == "0"
    assert answer["arrival_soc"] == "26.5"
    assert answer["stops"] is None and answer["stations_considered"] is None
    assert answer["route"] == {"km": "250.000", "minutes": 180, "ends_at": "destination"}
    assert answer["ferry"] is None and answer["note"] is None
    settings = answer["settings"]
    assert (settings["soc_min"], settings["margin_pct"], settings["corridor_km"]) == (10, 15, 3)
    assert settings["stop_soc_to"] == 80
    assert "CELEX:32023R1804" in settings["corridor_source"]["url"]
    assert answer["assumptions"] == ["departure_now", "average_consumption"]
    assert answer["road_data"]["licence"] == "ODbL 1.0"
    assert answer["vehicle"]["consumption_kwh_100km"] == 17
    assert osrm.asked == ["route"]  # a fit asks for no tables


async def test_the_floor_and_the_margin_can_be_set(client: AsyncClient) -> None:
    answer = await _fit(client, soc_min=20, margin_pct=0)

    assert answer["needed_kwh"] == "42.5"  # 250 × 17 / 100
    assert answer["available_kwh"] == "53.9"  # 77 × 70 %
    assert (answer["settings"]["soc_min"], answer["settings"]["margin_pct"]) == (20, 0)


async def _corridor(engine: AsyncEngine, osrm: FakeOsrm) -> None:
    """60 kWh at 16 kWh/100 km from 50 % to the 10 % floor: 24 kWh, 130.434 km with the
    margin, on a 400 km road. The corridor is the first 130.434 / 400 of the line, about
    30 km of the 93 the stand-in's line runs south."""
    osrm.steps = [drive(400, 300)]
    for sid, km in (("GR-A", 10), ("GR-B", 20), ("GR-FAR", 12), ("GR-PAST", 60)):
        await _station(engine, sid, km, evse(dc(50, flat("10.00"))))
    # A adds nothing; B adds 10 minutes; FAR is in the corridor but over the reach by road.
    osrm.ahead = {"GR-A": road(8, 10), "GR-B": road(20, 20), "GR-FAR": road(120, 140)}
    osrm.back = {"GR-A": road(300, 390), "GR-B": road(300, 200), "GR-FAR": road(200, 260)}


async def test_short_of_energy_ranks_the_stops_in_reach(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm
) -> None:
    await _corridor(engine, osrm)

    answer = await _fit(client, vehicle_id=str(CAR), soc_from=50)

    assert answer["fits"] is False
    assert answer["needed_kwh"] == "73.6"  # 400 × 16 / 100 × 1.15
    assert answer["available_kwh"] == "24"
    assert answer["shortfall_kwh"] == "49.6"
    assert answer["reach_km"] == "130.434"
    # B costs more by M2 (its detour is longer) but the rest fits after it, A's does not.
    assert [s["station"]["id"] for s in answer["stops"]] == ["GR-B", "GR-A"]
    assert [s["rank"] for s in answer["stops"]] == [1, 2]
    # PAST lies beyond the corridor's cut; FAR is in it but 140 km away by road.
    assert answer["stations_considered"] == 3
    assert answer["excluded"]["unreachable"] == 1
    b, a = answer["stops"]
    assert a["from_start"] == {"minutes": 8, "metres": 10000}
    assert a["detour"] == {"minutes": 8, "metres": 0}  # 8 + 300 − 300 min; 10 + 390 − 400 km
    assert b["detour"] == {"minutes": 20, "metres": 0}
    assert a["arrive_at"] == (DAY + timedelta(minutes=8)).isoformat()
    # Charged from 10 % to 80 %: 42 kWh drives 228.26 km with the margin.
    assert (a["then_km"], a["then_fits"]) == ("390.000", False)
    assert (b["then_km"], b["then_fits"]) == ("200.000", True)
    assert a["charge"]["kwh_billed"] == pytest.approx(42 / 0.9, abs=0.001)
    assert "stop_charge_from_soc_min" in answer["assumptions"]
    assert "reliability_not_priced" in answer["assumptions"]


async def test_a_stop_whose_point_is_in_doubt_is_left_out(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm
) -> None:
    await _corridor(engine, osrm)
    await seed_doubt(engine, "GR-B", "position_doubt")

    answer = await _fit(client, vehicle_id=str(CAR), soc_from=50)

    assert [s["station"]["id"] for s in answer["stops"]] == ["GR-A"]
    assert answer["stations_considered"] == 3
    assert answer["excluded"]["position_doubt"] == 1
    assert answer["excluded"]["unreachable"] == 1


async def test_the_corridor_width_is_the_radius_around_the_line(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm
) -> None:
    await _corridor(engine, osrm)
    async with driver_connection(engine) as conn:  # 2 km east of the line
        await conn.execute(
            "UPDATE locations SET geom = ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography"
            " WHERE id = 'GR-B'",
            ORIGIN_LON + 2 / (111.32 * 0.8157),
            _lat(20),
        )

    narrow = await _fit(client, vehicle_id=str(CAR), soc_from=50, corridor_km=1)
    wide = await _fit(client, vehicle_id=str(CAR), soc_from=50)

    assert [s["station"]["id"] for s in narrow["stops"]] == ["GR-A"]
    assert [s["station"]["id"] for s in wide["stops"]] == ["GR-B", "GR-A"]


async def test_the_limit_cuts_after_the_order(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm
) -> None:
    await _corridor(engine, osrm)

    answer = await _fit(client, vehicle_id=str(CAR), soc_from=50, limit=1)

    assert [s["station"]["id"] for s in answer["stops"]] == ["GR-B"]


async def test_a_ferry_ends_the_fit_at_the_port(client: AsyncClient, osrm: FakeOsrm) -> None:
    port = (23.637218, 37.948769)
    osrm.steps = [
        Step("driving", 2400.0, 300.0, ((23.6434, 37.942), port), "Ακτή Μιαούλη"),
        Step("ferry", 328193.7, 30000.0, (port, (25.14, 35.34)), "Πειραιάς - Ηράκλειο"),
        Step("driving", 2000.0, 200.0, ((25.14, 35.34), (25.1442, 35.3387)), ""),
    ]

    answer = await _fit(client)

    assert answer["route"] == {"km": "2.400", "minutes": 5, "ends_at": "port"}
    assert answer["ferry"] == {
        "name": "Πειραιάς - Ηράκλειο",
        "port": {"lat": port[1], "lon": port[0]},
        "km": "328.193",
    }
    assert "Πειραιάς - Ηράκλειο" in answer["note"]["el"]
    assert "λιμάνι" in answer["note"]["el"] and "port" in answer["note"]["en"]
    assert answer["fits"] is True


async def test_unknown_vehicle_is_404_before_any_road(client: AsyncClient, osrm: FakeOsrm) -> None:
    problem = await _problem(client, 404, vehicle_id=str(uuid.uuid4()))

    assert problem["code"] == "vehicle_not_found"
    assert osrm.asked == []


async def test_no_road_between_the_places_is_422(client: AsyncClient, osrm: FakeOsrm) -> None:
    osrm.steps = None

    assert (await _problem(client, 422))["code"] == "no_route"


async def test_without_roads_there_is_no_fit(client: AsyncClient, osrm: FakeOsrm) -> None:
    osrm.down = True

    assert (await _problem(client, 503))["code"] == "routing_unavailable"


async def test_without_tables_there_are_no_stops(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm
) -> None:
    await _corridor(engine, osrm)
    osrm.tables_down = True

    problem = await _problem(client, 503, vehicle_id=str(CAR), soc_from=50)
    assert problem["code"] == "routing_unavailable"


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"soc_from": 10}, "soc_at_floor"),
        ({"soc_from": 30, "soc_min": 30}, "soc_at_floor"),
        ({"stop_soc_to": 10}, "soc_at_floor"),
        ({"weights": {"vot_eur_h": 10}}, "validation_failed"),
        ({"destination": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON}}, "validation_failed"),
        ({"origin": {"lat": 45.0, "lon": ORIGIN_LON}}, "validation_failed"),
        ({"soc_min": 51}, "validation_failed"),
        ({"corridor_km": 21}, "validation_failed"),
    ],
    ids=["at-floor", "floor-set", "stop-at-floor", "unknown-field", "same-place", "outside",
         "floor-high", "corridor-wide"],
)  # fmt: skip
async def test_bad_requests_are_422(
    client: AsyncClient, osrm: FakeOsrm, changes: dict[str, Any], code: str
) -> None:
    assert (await _problem(client, 422, **changes))["code"] == code
    assert osrm.asked == []


async def test_energies_are_exact_decimals(client: AsyncClient) -> None:
    answer = await _fit(client)
    assert Decimal(answer["needed_kwh"]) == Decimal(250) * 17 / 100 * Decimal("1.15")


async def test_a_fit_that_fits_has_no_weather_and_asks_for_none(
    client: AsyncClient, forecasts: FakeForecasts
) -> None:
    answer = await _fit(client)
    assert answer["weather"] is None
    assert forecasts.asked == []


async def test_the_weather_is_at_the_first_stop_when_the_car_gets_there(
    client: AsyncClient, engine: AsyncEngine, osrm: FakeOsrm, forecasts: FakeForecasts
) -> None:
    await _corridor(engine, osrm)
    plain = await _fit(client, vehicle_id=str(CAR), soc_from=50)
    forecasts.forecast = _hourly(37.0)
    forecasts.asked.clear()

    answer = await _fit(client, vehicle_id=str(CAR), soc_from=50)

    first = answer["stops"][0]
    assert forecasts.asked == [(first["station"]["lat"], first["station"]["lon"])]
    weather = answer.pop("weather")
    assert weather["status"] == "ok"
    assert weather["at"] == "2026-12-17T10:00:00Z"  # B is reached at 12:20 Athens
    assert weather["band"] == "hot"
    assert weather["advice"] == ["weather.advice.hot.cabin", "weather.advice.hot.slower"]
    assert plain.pop("weather")["status"] == "unavailable"
    assert answer == plain  # stage 1 changes no figure
