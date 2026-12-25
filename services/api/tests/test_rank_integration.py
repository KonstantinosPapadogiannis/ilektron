# ruff: noqa: RUF001, RUF002, RUF003 -- Greek names, copy and the formula, not Latin letters.
"""``POST /v1/stations/rank`` (Φ4-T3, M2, ADR 0026) and ``POST /v1/handover/plan``, the
rank from a handover point (Φ4-T4), against the real schema (``make up``, Postgres on
:5442, Redis db 15). The roads come from a stand-in for OSRM, whose client has its own
tests (test_ranking_roads.py); everything else is the API's.

Every station sits due south of central Heraklion, at a distance chosen well away from
the radii the tests ask for: one degree of latitude there is 110.947 km on WGS84.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.clock import get_now
from ilektron_api.domain.ranking.rank import STAGES, Leg
from ilektron_api.domain.weather.advice import Forecast, Step
from ilektron_api.main import create_app
from ilektron_api.ranking.roads import Place, RoadsUnavailable
from ilektron_api.ranking.router import get_road_router
from ilektron_api.weather.config import load_weather_config
from ilektron_api.weather.service import WeatherService, get_weather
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

DAY = datetime(2026, 12, 17, 12, 0, tzinfo=ATHENS)  # a Thursday, inside N1's window
FRESH = DAY - timedelta(minutes=5)
QUIET = DAY - timedelta(hours=3)  # past N1's two hours: the operator's statuses are UNKNOWN
ORIGIN_LAT, ORIGIN_LON = 35.3387, 25.1442
KM_PER_DEGREE_LAT = 110.947
CCS, T2, CHADEMO = "IEC_62196_T2_COMBO", "IEC_62196_T2", "CHADEMO"
ALWAYS: dict[str, Any] = {"twentyfourseven": True}
MONDAY_MORNINGS: dict[str, Any] = {
    "twentyfourseven": False,
    "regular_hours": [{"weekday": 1, "period_begin": "08:00", "period_end": "09:00"}],
}
URL = "/v1/stations/rank"

# 60 kWh usable, 11 kW over three phases, CCS up to 150 kW on a flat curve: from 20 % to
# 80 % it stores 36 kWh, and a DC connector meters 40 at the 10 % loss of ranking.yaml.
CAR = uuid.UUID("00000000-0000-4000-8000-0000000000c1")
NO_DC_FIGURES = uuid.UUID("00000000-0000-4000-8000-0000000000c2")  # ADR 0024
ESTIMATED_CURVE = uuid.UUID("00000000-0000-4000-8000-0000000000c3")
FLAT_150 = [{"soc": 0, "kw": 150}, {"soc": 100, "kw": 150}]
VEHICLES = [
    (CAR, "Test", "Car 60", None, 60.0, 16.0, 11.0, 3, ["type2"], 150.0, ["ccs"],
     json.dumps(FLAT_150), False),
    (NO_DC_FIGURES, "Test", "Car 60", "no DC figures", 60.0, 16.0, 11.0, 3, ["type2"], None,
     ["ccs"], None, False),
    (ESTIMATED_CURVE, "Test", "Car 60", "estimated curve", 60.0, 16.0, 11.0, 3, ["type2"],
     150.0, ["ccs"], json.dumps(FLAT_150), True),
]  # fmt: skip


def flat(eur: str) -> dict[str, Any]:
    """One flat fee and no VAT declared, as the registry holds it: the total is the fee."""
    return {
        "currency": "EUR",
        "type": "AD_HOC_PAYMENT",
        "elements": [{"price_components": [{"type": "FLAT", "price": eur}]}],
    }


@dataclass(frozen=True)
class Plug:
    standard: str
    power_type: str
    kw: float | None
    tariffs: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class Evse:
    plugs: tuple[Plug, ...]
    status: str = "AVAILABLE"
    parking: tuple[str, ...] = ()


def dc(kw: float, *tariffs: Mapping[str, Any], standard: str = CCS) -> Plug:
    return Plug(standard, "DC", kw, tariffs)


def ac(kw: float, *tariffs: Mapping[str, Any]) -> Plug:
    return Plug(T2, "AC_3_PHASE", kw, tariffs)


def evse(*plugs: Plug, status: str = "AVAILABLE", parking: tuple[str, ...] = ()) -> Evse:
    return Evse(plugs, status, parking)


def road(minutes: float, km: float) -> Leg:
    return Leg(seconds=minutes * 60, metres=km * 1000)


@dataclass
class FakeRoads:
    """OSRM's stand-in: the road to each station it knows, none to the others. It keeps
    every question it is asked."""

    roads: dict[str, Leg] = field(default_factory=dict)
    down: bool = False
    asked: list[tuple[Place, dict[str, Place]]] = field(default_factory=list)

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        self.asked.append((origin, dict(stops)))
        if self.down:
            raise RoadsUnavailable("1 of 1 tables failed")
        return {key: self.roads.get(key) for key in stops}


CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


@dataclass
class FakeForecasts:
    """MET's stand-in behind the cache: one forecast for every place, or none."""

    forecast: Forecast | None = None
    asked: list[tuple[float, float]] = field(default_factory=list)

    async def get(self, lat: float, lon: float, now: datetime) -> Forecast | None:
        self.asked.append((lat, lon))
        return self.forecast


class _Forecasts:
    def __init__(self, fake: FakeForecasts) -> None:
        self.fake = fake

    async def forecast(self, lat: float, lon: float, now: datetime) -> Forecast | None:
        return await self.fake.get(lat, lon, now)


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
        await conn.execute(
            "INSERT INTO operators (country_code, party_id, name_raw) VALUES ('GR', 'PPC', 'T')"
        )
        await conn.execute(
            "INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)"
            " VALUES (1, $1, $2)",
            FRESH,
            DAY,
        )
        await conn.executemany(
            "INSERT INTO vehicles (id, brand, model, variant, usable_kwh,"
            " consumption_kwh_100km, obc_kw, ac_phases, ac_ports, dc_max_kw, dc_ports,"
            " dc_curve, dc_curve_is_default, source, source_url)"
            " VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::jsonb, $13,"
            " 'open-ev-data', 'https://example.org/ev-data.json')",
            VEHICLES,
        )
    yield eng
    await eng.dispose()


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock()


@pytest.fixture
def roads() -> FakeRoads:
    return FakeRoads()


@pytest.fixture
def forecasts() -> FakeForecasts:
    return FakeForecasts()


@asynccontextmanager
async def _running_client(
    engine: AsyncEngine,
    clock: FrozenClock,
    roads: FakeRoads,
    redis_db: str,
    root_path: str = "",
    forecasts: FakeForecasts | None = None,
) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_db, _env_file=None
    )
    app = create_app(settings)
    app.dependency_overrides[get_now] = lambda: clock.now
    app.dependency_overrides[get_road_router] = lambda: roads
    weather = WeatherService(
        _Forecasts(forecasts or FakeForecasts()), load_weather_config(CONFIG_DIR / "weather.yaml")
    )
    app.dependency_overrides[get_weather] = lambda: weather
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app, root_path=root_path)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


@pytest.fixture
async def client(
    engine: AsyncEngine,
    clock: FrozenClock,
    roads: FakeRoads,
    redis_db: str,
    forecasts: FakeForecasts,
) -> AsyncIterator[AsyncClient]:
    async with _running_client(engine, clock, roads, redis_db, forecasts=forecasts) as c:
        yield c


async def _tariff(conn: Any, tariff: Mapping[str, Any]) -> int:
    """The tariff's row, inserted the first time it is seen (tariffs are kept by content)."""
    raw = json.dumps(tariff, sort_keys=True)
    content_hash = hashlib.sha256(raw.encode()).hexdigest()
    tariff_id: int | None = await conn.fetchval(
        "SELECT id FROM tariffs WHERE content_hash = $1", content_hash
    )
    if tariff_id is None:
        tariff_id = await conn.fetchval(
            "INSERT INTO tariffs (content_hash, currency, type, elements, raw)"
            " VALUES ($1, $2, $3, $4, $5) RETURNING id",
            content_hash,
            tariff["currency"],
            tariff["type"],
            json.dumps(tariff["elements"]),
            raw,
        )
    assert tariff_id is not None
    return tariff_id


async def _station(
    engine: AsyncEngine,
    location_id: str,
    km_south: float,
    *evses: Evse,
    name: str | None = "Σταθμός δοκιμής",
    opening_times: Mapping[str, Any] | None = ALWAYS,
    publish: bool = True,
    removed: bool = False,
) -> list[tuple[int, int]]:
    """A location ``km_south`` of the origin; returns each plug's (EVSE id, connector id)."""
    ids: list[tuple[int, int]] = []
    async with driver_connection(engine) as conn:
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city, country, geom,
                time_zone, twentyfourseven, opening_times, publish, is_test, last_updated,
                removed_at
            ) VALUES (
                $1, 'GR', 'PPC', 1, $2, 'Οδός 1', 'Ηράκλειο', 'GRC',
                ST_SetSRID(ST_MakePoint($4, $3), 4326)::geography, 'Europe/Athens', $5, $6,
                $7, false, $8, $9
            )
            """,
            location_id,
            name,
            ORIGIN_LAT - km_south / KM_PER_DEGREE_LAT,
            ORIGIN_LON,
            None if opening_times is None else bool(opening_times.get("twentyfourseven")),
            None if opening_times is None else json.dumps(opening_times),
            publish,
            FRESH,
            FRESH if removed else None,
        )
        for n, e in enumerate(evses):
            evse_id = await conn.fetchval(
                "INSERT INTO evses (location_id, ocpi_uid, status, status_since, last_updated,"
                " parking_restrictions) VALUES ($1, $2, $3, $4, $4, $5) RETURNING id",
                location_id,
                f"EVSE{n}",
                e.status,
                FRESH,
                list(e.parking),
            )
            for i, p in enumerate(e.plugs):
                connector_id = await conn.fetchval(
                    "INSERT INTO connectors (evse_id, ocpi_id, standard, format, power_type,"
                    " max_voltage, max_amperage, kw, last_updated)"
                    " VALUES ($1, $2, $3, 'CABLE', $4, 400, 32, $5, $6) RETURNING id",
                    evse_id,
                    str(i),
                    p.standard,
                    p.power_type,
                    p.kw,
                    FRESH,
                )
                for position, tariff in enumerate(p.tariffs):
                    await conn.execute(
                        "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                        " VALUES ($1, $2, $3)",
                        connector_id,
                        position,
                        await _tariff(conn, tariff),
                    )
                ids.append((evse_id, connector_id))
    return ids


async def _operator_last_changed(engine: AsyncEngine, at: datetime) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute("UPDATE operator_heartbeats SET last_change_at = $1", at)


def _body(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "vehicle_id": str(CAR),
        "lat": ORIGIN_LAT,
        "lon": ORIGIN_LON,
        "soc_from": 20,
        "soc_to": 80,
    }
    body.update(changes)
    return body


async def _rank(client: AsyncClient, **changes: Any) -> dict[str, Any]:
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


def _ids(answer: Mapping[str, Any]) -> list[str]:
    return [option["station"]["id"] for option in answer["options"]]


async def _golden(engine: AsyncEngine, roads: FakeRoads) -> list[tuple[int, int]]:
    """The brief's example: Β costs 14.10 € and takes 16 + 24 = 40 minutes, Α costs 10.00 €
    and takes 10 + 48 = 58 minutes."""
    await _station(engine, "GR-A", 4, evse(dc(50, flat("10.00"))), name="Α")
    plugs = await _station(engine, "GR-B", 8, evse(dc(100, flat("14.10"))), name="Β")
    roads.roads = {"GR-A": road(10, 6.5), "GR-B": road(16, 12)}
    return plugs


# --- the order and its explanation ----------------------------------------------------


async def test_the_brief_golden_puts_the_dearer_faster_station_first(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    answer = await _rank(client)

    assert _ids(answer) == ["GR-B", "GR-A"]
    assert [o["rank"] for o in answer["options"]] == [1, 2]
    assert [o["minutes"] for o in answer["options"]] == [40, 58]
    # 14.10 + 20 × 40 / 60 and 10.00 + 20 × 58 / 60
    assert [o["cost_eur"] for o in answer["options"]] == ["27.43", "29.33"]
    explanation = answer["explanation"]
    assert explanation == {
        "kind": "costs_more_saves_time",
        "extra_cost_eur": "4.10",
        "minutes_saved": 18,
        "vot_eur_h": "20",
        "time_value_eur": "6.00",
        "gain_eur": "1.90",
        "text": {
            "el": "Ο σταθμός «Β» κοστίζει 4,10 € περισσότερο αλλά γλιτώνει 18 λεπτά· "
            "με αξία χρόνου 20 €/ώρα κερδίζει κατά 1,90 €.",
            "en": "Β costs €4.10 more but saves 18 minutes; "
            "with time valued at €20/hour, it comes out €1.90 ahead.",
        },
    }


async def test_an_option_says_where_on_what_when_and_for_how_much(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    ((evse_id, connector_id),) = await _golden(engine, roads)

    first = (await _rank(client))["options"][0]

    assert datetime.fromisoformat(first.pop("arrive_at")) == DAY + timedelta(minutes=16)
    assert first == {
        "rank": 1,
        "station": {
            "id": "GR-B",
            "name": "Β",
            "brand": None,
            "address": "Οδός 1",
            "city": "Ηράκλειο",
            "lat": pytest.approx(ORIGIN_LAT - 8 / KM_PER_DEGREE_LAT, abs=1e-9),
            "lon": pytest.approx(ORIGIN_LON, abs=1e-9),
            "hours": {"always": True, "regular": []},
            "doubt": None,
        },
        "connector": {
            "id": connector_id,
            "evse_id": evse_id,
            "socket": "T2_COMBO",
            "standard": CCS,
            "current": "DC",
            "kw": 100.0,
            "status": "AVAILABLE",
            "stale": False,
        },
        "drive": {"minutes": 16, "metres": 12000},
        "wait_minutes": 0,
        "charge": {"minutes": 24, "kw": 100.0, "kwh_billed": 40.0, "loss": 0.1},
        "minutes": 40,
        "opening": "open",
        "price": {
            "low": "14.10",
            "high": "14.10",
            "currency": "EUR",
            "tariffs": 1,
            "vat_declared": False,
        },
        "money_eur": "14.10",
        "cost_eur": "27.43",
    }


async def test_the_answer_says_what_it_ranked_and_on_which_assumptions(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    answer = await _rank(client)

    assert answer["vehicle"] == {
        "id": str(CAR),
        "brand": "Test",
        "model": "Car 60",
        "variant": None,
        "usable_kwh": 60.0,
        "dc_curve_is_default": False,
    }
    assert answer["origin"] == {"lat": ORIGIN_LAT, "lon": ORIGIN_LON}
    assert datetime.fromisoformat(answer["departure_at"]) == DAY
    assert (answer["soc_from"], answer["soc_to"], answer["radius_km"]) == (20, 80, 15)
    assert answer["energy_kwh"] == 36.0
    assert answer["plans"] == {"ac": None, "dc": None}
    assert answer["weights"] == {"vot_eur_h": "20", "detour_eur_km": "0"}
    assert answer["stations_considered"] == 2
    assert answer["excluded"] == dict.fromkeys(STAGES, 0)
    assert answer["assumptions"] == [
        "departure_now",
        "soc_from_at_plug_in",
        "leaves_when_charged",
        "reliability_not_priced",
    ]
    losses = answer["losses"]
    assert losses["ac"] == [
        {"from_kw": 0.0, "fraction": 0.242},
        {"from_kw": 4.1, "fraction": 0.128},
        {"from_kw": 11.0, "fraction": 0.07},
    ]
    assert losses["dc"] == 0.1
    assert losses["source"]["publisher"] == "ADAC"
    assert losses["source"]["url"].startswith("https://www.adac.de/")
    assert answer["road_data"] == {
        "source": "© OpenStreetMap contributors, Geofabrik extract greece-latest.osm.pbf",
        "licence": "ODbL 1.0",
        "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
        "as_of": "2026-12-15T21:21:14Z",
    }


async def test_a_request_may_weigh_time_and_distance_its_own_way(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    free_time = await _rank(client, weights={"vot_eur_h": 0})
    assert _ids(free_time) == ["GR-A", "GR-B"]
    assert free_time["weights"] == {"vot_eur_h": "0", "detour_eur_km": "0"}
    assert free_time["explanation"]["kind"] == "cheaper_but_slower"

    # Α: 10.00 + 0.5 × 6.5 km = 13.25 €; Β: 14.10 + 0.5 × 12 km = 20.10 €.
    per_km = await _rank(client, weights={"detour_eur_km": "0.5"})
    assert _ids(per_km) == ["GR-A", "GR-B"]
    assert per_km["weights"] == {"vot_eur_h": "20", "detour_eur_km": "0.5"}
    assert [o["money_eur"] for o in per_km["options"]] == ["13.25", "20.10"]


async def test_a_station_carries_its_week_when_the_registry_gives_one(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    weekdays = {
        "twentyfourseven": False,
        "regular_hours": [
            {"weekday": d, "period_begin": "08:00", "period_end": "21:00"} for d in range(1, 6)
        ],
    }
    await _station(engine, "GR-WEEK", 4, evse(dc(50, flat("10.00"))), opening_times=weekdays)
    await _station(engine, "GR-NONE", 6, evse(dc(50, flat("12.00"))), opening_times=None)
    roads.roads = {"GR-WEEK": road(10, 6.5), "GR-NONE": road(12, 8)}

    answer = await _rank(client)

    assert [o["station"]["hours"] for o in answer["options"]] == [
        {
            "always": False,
            "regular": [{"weekday": d, "begin": "08:00", "end": "21:00"} for d in range(1, 6)],
        },
        None,
    ]


async def test_the_limit_cuts_the_list_and_one_option_has_no_explanation(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    answer = await _rank(client, limit=1)

    assert _ids(answer) == ["GR-B"]
    assert answer["explanation"] is None


# --- prices ---------------------------------------------------------------------------


async def test_a_minimum_price_from_the_registry_is_applied(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    energy = {"type": "ENERGY", "price": "0.10", "vat": "24", "step_size": 1}
    tariff = {
        "currency": "EUR",
        "type": "AD_HOC_PAYMENT",
        "elements": [{"price_components": [energy]}],
        "min_price": {"excl_vat": 8.0, "incl_vat": 9.92},
    }
    await _station(engine, "GR-MIN", 4, evse(dc(50, tariff)))
    roads.roads = {"GR-MIN": road(10, 6.5)}

    (option,) = (await _rank(client))["options"]

    # 40 kWh at 0.10 € is 4.00 € before VAT, under the 8.00 € minimum; 8.00 € + 24 %.
    assert option["price"] == {
        "low": "9.92",
        "high": "9.92",
        "currency": "EUR",
        "tariffs": 1,
        "vat_declared": True,
    }


async def test_every_current_tariff_of_a_connector_is_priced_and_the_dearest_ranks(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-TWO", 4, evse(dc(50, flat("10.00"), flat("12.00"))))
    roads.roads = {"GR-TWO": road(10, 6.5)}

    (option,) = (await _rank(client))["options"]

    assert option["price"]["low"] == "10.00"
    assert option["price"]["high"] == "12.00"
    assert option["price"]["tariffs"] == 2
    assert option["money_eur"] == "12.00"


async def test_a_connector_without_a_tariff_ranks_after_the_priced_ones(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-UNPRICED", 2, evse(dc(150)))
    await _station(engine, "GR-PRICED", 6, evse(dc(50, flat("30.00"))))
    roads.roads = {"GR-UNPRICED": road(4, 2.5), "GR-PRICED": road(10, 6.5)}

    answer = await _rank(client)

    assert _ids(answer) == ["GR-PRICED", "GR-UNPRICED"]
    unpriced = answer["options"][1]
    assert (unpriced["price"], unpriced["money_eur"], unpriced["cost_eur"]) == (None, None, None)
    assert answer["explanation"] is None


# --- what drops out, and why ----------------------------------------------------------


async def _every_stage(engine: AsyncEngine, roads: FakeRoads) -> None:
    """Within the radius, one station per stage a station can drop out at and one that
    makes it; outside it, or not shown, four the ranking never considers."""
    fee = flat("10.00")
    await _station(engine, "GR-INC", 2, evse(dc(50, fee, standard=CHADEMO)))
    await _station(engine, "GR-OOS", 3, evse(dc(50, fee), status="OUTOFORDER"))
    await _station(engine, "GR-RES", 4, evse(dc(50, fee), parking=("CUSTOMERS",)))
    # Its pin was found by hand to be somewhere else (ADR 0033).
    await _station(engine, "GR-DOUBT", 4.5, evse(dc(50, fee)))
    await seed_doubt(engine, "GR-DOUBT", "position_doubt")
    await _station(engine, "GR-UNR", 5, evse(dc(50, fee)))
    await _station(engine, "GR-CLO", 6, evse(dc(50, fee)), opening_times=MONDAY_MORNINGS)
    await _station(engine, "GR-OK", 7, evse(dc(50, fee)), opening_times=None)
    await _station(engine, "GR-FAR", 20, evse(dc(50, fee)))
    await _station(engine, "GR-HIDDEN", 3, evse(dc(50, fee)), publish=False)
    await _station(engine, "GR-GONE", 3, evse(dc(50, fee)), removed=True)
    await _station(engine, "GR-EMPTY", 3)
    roads.roads = {"GR-CLO": road(8, 6), "GR-OK": road(9, 7)}


async def test_the_stations_that_drop_out_are_counted_by_their_stage(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _every_stage(engine, roads)

    answer = await _rank(client)

    assert _ids(answer) == ["GR-OK"]
    assert answer["options"][0]["opening"] == "unknown"
    assert answer["stations_considered"] == 7
    assert answer["excluded"] == {
        "incompatible": 1,
        "out_of_service": 1,
        "restricted": 1,
        "position_doubt": 1,
        "unreachable": 1,
        "closed": 1,
    }


async def test_only_the_stations_worth_driving_to_are_routed(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _every_stage(engine, roads)

    await _rank(client)

    ((origin, stops),) = roads.asked
    assert origin == Place(lat=ORIGIN_LAT, lon=ORIGIN_LON)
    assert sorted(stops) == ["GR-CLO", "GR-OK", "GR-UNR"]
    assert stops["GR-OK"].lat == pytest.approx(ORIGIN_LAT - 7 / KM_PER_DEGREE_LAT, abs=1e-9)
    assert stops["GR-OK"].lon == pytest.approx(ORIGIN_LON, abs=1e-9)


async def test_an_address_in_doubt_ranks_as_usual_and_carries_its_note(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-ADDR", 4, evse(dc(50, flat("10.00"))))
    await _station(engine, "GR-CLEARED", 6, evse(dc(50, flat("10.00"))))
    await seed_doubt(engine, "GR-ADDR", "address_doubt")
    await seed_doubt(engine, "GR-CLEARED", "position_doubt", resolved=True)
    roads.roads = {"GR-ADDR": road(10, 6.5), "GR-CLEARED": road(12, 8)}

    answer = await _rank(client)

    assert {o["station"]["id"]: o["station"]["doubt"] for o in answer["options"]} == {
        "GR-ADDR": "address",
        "GR-CLEARED": None,
    }
    assert answer["excluded"]["position_doubt"] == 0


async def test_a_station_for_customers_only_is_kept_when_asked(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-RES", 4, evse(dc(50, flat("10.00")), parking=("CUSTOMERS",)))
    roads.roads = {"GR-RES": road(10, 6.5)}

    answer = await _rank(client, public_only=False)

    assert _ids(answer) == ["GR-RES"]


async def test_a_quiet_operator_leaves_the_wait_and_the_cost_unknown(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-A", 4, evse(dc(50, flat("10.00"))))
    await _operator_last_changed(engine, QUIET)
    roads.roads = {"GR-A": road(10, 6.5)}

    (option,) = (await _rank(client))["options"]

    assert (option["connector"]["status"], option["connector"]["stale"]) == ("UNKNOWN", True)
    assert (option["wait_minutes"], option["minutes"]) == (None, None)
    assert (option["money_eur"], option["cost_eur"]) == ("10.00", None)


async def test_a_socket_filter_keeps_only_those_sockets(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-MIX", 4, evse(dc(100, flat("14.10"))), evse(ac(22, flat("6.00"))))
    await _station(engine, "GR-DC", 6, evse(dc(150, flat("9.00"))))
    roads.roads = {"GR-MIX": road(10, 6.5), "GR-DC": road(12, 8)}

    answer = await _rank(client, sockets=["T2"])

    assert [(o["station"]["id"], o["connector"]["socket"]) for o in answer["options"]] == [
        ("GR-MIX", "T2")
    ]
    assert answer["excluded"]["incompatible"] == 1


# --- the vehicle ------------------------------------------------------------------------


async def test_a_car_without_dc_figures_gets_ac_options_and_no_dc_plan(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-MIX", 4, evse(dc(100, flat("14.10"))), evse(ac(22, flat("6.00"))))
    await _station(engine, "GR-DC", 6, evse(dc(150, flat("9.00"))))
    roads.roads = {"GR-MIX": road(10, 6.5), "GR-DC": road(12, 8)}

    answer = await _rank(client, vehicle_id=str(NO_DC_FIGURES))

    assert answer["plans"] == {"ac": None, "dc": "no_curve"}
    (option,) = answer["options"]
    assert option["station"]["id"] == "GR-MIX"
    assert (option["connector"]["current"], option["connector"]["socket"]) == ("AC", "T2")
    # 11 kW from the on-board charger, 7 % lost: 36 / 0.93 = 38.71 kWh in 212 minutes.
    assert option["charge"] == {"minutes": 212, "kw": 11.0, "kwh_billed": 38.71, "loss": 0.07}
    assert answer["excluded"]["incompatible"] == 1


async def test_an_estimated_dc_curve_is_used_and_said_so(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    answer = await _rank(client, vehicle_id=str(ESTIMATED_CURVE))

    assert _ids(answer) == ["GR-B", "GR-A"]
    assert answer["vehicle"]["dc_curve_is_default"] is True
    assert "dc_curve_estimated" in answer["assumptions"]


async def test_an_unknown_vehicle_is_a_404_problem(client: AsyncClient, roads: FakeRoads) -> None:
    problem = await _problem(client, 404, vehicle_id=str(uuid.UUID(int=7)))

    assert problem["code"] == "vehicle_not_found"
    assert roads.asked == []


# --- the roads ------------------------------------------------------------------------


async def test_roads_that_cannot_be_had_are_a_503_problem(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-A", 4, evse(dc(50, flat("10.00"))))
    roads.down = True

    problem = await _problem(client, 503)

    assert problem["code"] == "routing_unavailable"
    assert problem["instance"] == URL


async def test_behind_the_proxy_a_problem_names_the_path_the_client_asked_for(
    engine: AsyncEngine, clock: FrozenClock, roads: FakeRoads, redis_db: str
) -> None:
    # Caddy serves the API under /api (uvicorn --root-path /api), as every other problem
    # of the API already says.
    await _station(engine, "GR-A", 4, evse(dc(50, flat("10.00"))))
    roads.down = True
    async with _running_client(engine, clock, roads, redis_db, root_path="/api") as c:
        missing = await c.post(f"/api{URL}", json=_body(vehicle_id=str(uuid.UUID(int=7))))
        down = await c.post(f"/api{URL}", json=_body())
        invalid = await c.post(f"/api{URL}", json=_body(soc_to=1))

    assert [r.status_code for r in (missing, down, invalid)] == [404, 503, 422]
    assert {r.json()["instance"] for r in (missing, down, invalid)} == {f"/api{URL}"}


async def test_with_nothing_worth_driving_to_the_roads_are_not_asked(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _station(engine, "GR-INC", 2, evse(dc(50, flat("10.00"), standard=CHADEMO)))
    roads.down = True

    answer = await _rank(client)

    assert (answer["options"], answer["explanation"]) == ([], None)
    assert answer["excluded"]["incompatible"] == 1
    assert roads.asked == []


# --- the request ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"soc_from": 80, "soc_to": 80},
        {"soc_from": 80, "soc_to": 20},
        {"soc_from": -1},
        {"soc_to": 101},
        {"lat": 33.99},
        {"lat": 42.01},
        {"lon": 18.99},
        {"lon": 30.01},
        {"radius_km": 0},
        {"radius_km": 51},
        {"limit": 0},
        {"limit": 21},
        {"sockets": []},
        {"sockets": ["DOMESTIC_F"]},
        {"weights": {"vot_eur_h": -1}},
        {"weights": {"detour_eur_km": 11}},
        {"vehicle": str(CAR)},
    ],
    ids=lambda changes: ",".join(f"{k}={v}" for k, v in changes.items()),
)
async def test_a_request_outside_the_contract_is_a_422_problem(
    client: AsyncClient, roads: FakeRoads, changes: dict[str, Any]
) -> None:
    problem = await _problem(client, 422, **changes)

    assert problem["code"] == "validation_failed"
    assert roads.asked == []


# --- the handover plan: the rank from a point (Φ4-T4) ----------------------------------

PLAN_URL = "/v1/handover/plan"
POINT = "her-test"
POINT_KM_SOUTH = 10.0  # the plan's radius is drawn around the point, not the origin


async def _point(engine: AsyncEngine, km_south: float = POINT_KM_SOUTH) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute(
            "INSERT INTO handover_points (slug, position, name_el, name_en, kind, geom, source)"
            " VALUES ($1, 1, 'Σημείο δοκιμής', 'Test point', 'city',"
            " ST_SetSRID(ST_MakePoint($3, $2), 4326)::geography,"
            " 'https://www.openstreetmap.org/node/1')",
            POINT,
            ORIGIN_LAT - km_south / KM_PER_DEGREE_LAT,
            ORIGIN_LON,
        )


def _plan_body(**changes: Any) -> dict[str, Any]:
    """A plan from the point; a change to None leaves that field out."""
    body: dict[str, Any] = {"vehicle_id": str(CAR), "point": POINT, "soc_from": 20, "soc_to": 80}
    body.update(changes)
    return {key: value for key, value in body.items() if value is not None}


async def _plan(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    r = await client.post(PLAN_URL, json=_plan_body(**changes))
    assert r.status_code == 200, r.text
    answer: dict[str, Any] = r.json()
    return answer


async def _plan_problem(client: AsyncClient, status: int, **changes: Any) -> dict[str, Any]:
    r = await client.post(PLAN_URL, json=_plan_body(**changes))
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    problem: dict[str, Any] = r.json()
    return problem


async def test_a_plan_leaves_out_a_station_whose_point_is_in_doubt(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _point(engine)
    await _station(engine, "GR-NEAR", POINT_KM_SOUTH + 2, evse(dc(50, flat("10.00"))))
    await _station(engine, "GR-DOUBT", POINT_KM_SOUTH + 1, evse(dc(50, flat("10.00"))))
    await seed_doubt(engine, "GR-DOUBT", "position_doubt")
    roads.roads = {"GR-NEAR": road(4, 2.5), "GR-DOUBT": road(2, 1.2)}

    answer = await _plan(client)

    assert _ids(answer) == ["GR-NEAR"]
    assert answer["excluded"]["position_doubt"] == 1
    ((_, stops),) = roads.asked
    assert sorted(stops) == ["GR-NEAR"]


async def test_a_plan_from_a_point_ranks_the_chargers_around_the_point(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _point(engine)
    # 12 km from the point and 22 from the origin; 8 km from the origin and 18 from the point.
    await _station(engine, "GR-BY-POINT", POINT_KM_SOUTH + 12, evse(dc(50, flat("10.00"))))
    await _station(engine, "GR-BY-ORIGIN", -8, evse(dc(50, flat("10.00"))))
    roads.roads = {"GR-BY-POINT": road(14, 12.5)}

    answer = await _plan(client)

    point_lat = ORIGIN_LAT - POINT_KM_SOUTH / KM_PER_DEGREE_LAT
    assert answer["origin"] == {
        "point": POINT,
        "lat": pytest.approx(point_lat, abs=1e-9),
        "lon": pytest.approx(ORIGIN_LON, abs=1e-9),
    }
    assert _ids(answer) == ["GR-BY-POINT"]
    assert answer["stations_considered"] == 1
    ((origin, stops),) = roads.asked
    assert origin.lat == pytest.approx(point_lat, abs=1e-9)
    assert origin.lon == pytest.approx(ORIGIN_LON, abs=1e-9)
    assert sorted(stops) == ["GR-BY-POINT"]


async def test_a_plan_from_coordinates_is_the_rank_from_there(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)

    rank = await _rank(client)
    plan = await _plan(client, point=None, lat=ORIGIN_LAT, lon=ORIGIN_LON)

    assert plan.pop("origin") == {"point": None, "lat": ORIGIN_LAT, "lon": ORIGIN_LON}
    assert plan.pop("range_added_km") == 225
    assert plan.pop("weather")["status"] == "unavailable"
    del rank["origin"]
    assert plan == rank


async def test_the_plan_says_how_far_the_charge_takes_the_car_never_rounding_up(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    await _point(engine)

    # 60 kWh from 20 % to 80 % stores 36 kWh: 225 km at 16 kWh/100 km.
    assert (await _plan(client))["range_added_km"] == 225
    # To 77 %, 34.2 kWh: 213.75 km.
    assert (await _plan(client, soc_to=77))["range_added_km"] == 213


async def test_a_plan_for_a_car_without_dc_figures_offers_ac_and_no_dc_plan(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    # ADR 0024: AC only, or no DC plan said in so many words; never an assumed power.
    await _point(engine, km_south=0)
    await _station(engine, "GR-MIX", 4, evse(dc(100, flat("14.10"))), evse(ac(22, flat("6.00"))))
    await _station(engine, "GR-DC", 6, evse(dc(150, flat("9.00"))))
    roads.roads = {"GR-MIX": road(10, 6.5), "GR-DC": road(12, 8)}

    answer = await _plan(client, vehicle_id=str(NO_DC_FIGURES))

    assert answer["plans"] == {"ac": None, "dc": "no_curve"}
    assert [(o["station"]["id"], o["connector"]["current"]) for o in answer["options"]] == [
        ("GR-MIX", "AC")
    ]
    assert answer["excluded"]["incompatible"] == 1


async def test_a_plan_leaves_out_chargers_for_customers_only(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _point(engine, km_south=0)
    await _station(engine, "GR-RES", 4, evse(dc(50, flat("10.00")), parking=("CUSTOMERS",)))
    roads.roads = {"GR-RES": road(10, 6.5)}

    answer = await _plan(client)

    assert answer["options"] == []
    assert answer["excluded"]["restricted"] == 1


async def test_a_plan_from_an_unknown_point_is_a_404_problem(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _point(engine)
    await _station(engine, "GR-A", POINT_KM_SOUTH, evse(dc(50, flat("10.00"))))

    problem = await _plan_problem(client, 404, point="nowhere")

    assert problem["code"] == "point_not_found"
    assert roads.asked == []


async def test_a_plan_for_an_unknown_vehicle_is_a_404_problem(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _point(engine)

    problem = await _plan_problem(client, 404, vehicle_id=str(uuid.UUID(int=7)))

    assert problem["code"] == "vehicle_not_found"
    assert roads.asked == []


async def test_behind_the_proxy_a_plan_problem_names_the_path_the_client_asked_for(
    engine: AsyncEngine, clock: FrozenClock, roads: FakeRoads, redis_db: str
) -> None:
    await _point(engine, km_south=0)
    await _station(engine, "GR-A", 4, evse(dc(50, flat("10.00"))))
    roads.down = True
    async with _running_client(engine, clock, roads, redis_db, root_path="/api") as c:
        missing = await c.post(f"/api{PLAN_URL}", json=_plan_body(point="nowhere"))
        down = await c.post(f"/api{PLAN_URL}", json=_plan_body())
        invalid = await c.post(f"/api{PLAN_URL}", json=_plan_body(soc_to=1))

    assert [r.status_code for r in (missing, down, invalid)] == [404, 503, 422]
    assert down.json()["code"] == "routing_unavailable"
    assert {r.json()["instance"] for r in (missing, down, invalid)} == {f"/api{PLAN_URL}"}


@pytest.mark.parametrize(
    "changes",
    [
        {"lat": ORIGIN_LAT, "lon": ORIGIN_LON},
        {"point": None},
        {"point": None, "lat": ORIGIN_LAT},
        {"point": None, "lon": ORIGIN_LON},
        {"point": None, "lat": 33.99, "lon": ORIGIN_LON},
        {"point": None, "lat": ORIGIN_LAT, "lon": 30.01},
        {"point": "Her Test"},
        {"point": "-her"},
        {"point": "h" * 65},
        {"soc_from": 80, "soc_to": 80},
        {"soc_from": 80, "soc_to": 20},
        {"radius_km": 0},
        {"radius_km": 51},
        {"limit": 0},
        {"limit": 21},
        # The plan weighs time as config/ranking.yaml does and offers public chargers only.
        {"weights": {"vot_eur_h": 30}},
        {"sockets": ["T2"]},
        {"public_only": False},
    ],
    ids=lambda changes: ",".join(f"{k}={v}" for k, v in changes.items()),
)
async def test_a_plan_request_outside_the_contract_is_a_422_problem(
    client: AsyncClient, roads: FakeRoads, changes: dict[str, Any]
) -> None:
    problem = await _plan_problem(client, 422, **changes)

    assert problem["code"] == "validation_failed"
    assert roads.asked == []


# --- Weather at the charge (M19 stage 1, ADR 0029) ---------------------------------


def _hourly(temp: float) -> Forecast:
    start = DAY.astimezone(UTC).replace(minute=0)
    return Forecast(
        updated_at=start - timedelta(hours=1),
        steps=tuple(Step(start + timedelta(hours=h), temp + h / 10) for h in range(48)),
    )


async def test_the_plan_gives_the_weather_at_the_first_station_when_the_car_gets_there(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads, forecasts: FakeForecasts
) -> None:
    await _point(engine)
    await _station(engine, "GR-NEAR", POINT_KM_SOUTH + 5, evse(dc(50, flat("10.00"))))
    roads.roads = {"GR-NEAR": road(95, 6)}  # arrives at 13:35 Athens, 11:35 UTC
    forecasts.forecast = _hourly(3.0)

    answer = await _plan(client)

    weather = answer["weather"]
    first = answer["options"][0]
    assert forecasts.asked == [(first["station"]["lat"], first["station"]["lon"])]
    assert weather["status"] == "ok"
    assert weather["at"] == "2026-12-17T12:00:00Z"  # the step closest to 11:35 UTC
    assert weather["temp_c"] == pytest.approx(3.2)
    assert weather["forecast_updated_at"] == "2026-12-17T09:00:00Z"
    assert weather["band"] == "cold"
    assert weather["advice"] == [
        "weather.advice.cold.precondition",
        "weather.advice.cold.cabin",
        "weather.advice.cold.slower",
    ]
    assert weather["limits_status"] == "approved"
    assert weather["source"] == {
        "name": "MET Norway",
        "attribution": "Data from MET Norway",
        "license_url": "https://api.met.no/doc/License",
    }


async def test_the_weather_changes_nothing_else_in_the_plan(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads, forecasts: FakeForecasts
) -> None:
    await _golden(engine, roads)
    plain = await _plan(client, point=None, lat=ORIGIN_LAT, lon=ORIGIN_LON)
    forecasts.forecast = _hourly(-5.0)
    cold = await _plan(client, point=None, lat=ORIGIN_LAT, lon=ORIGIN_LON)

    assert plain.pop("weather")["status"] == "unavailable"
    assert cold.pop("weather")["band"] == "cold"
    assert cold == plain


async def test_without_a_forecast_the_plan_says_unavailable_and_nothing_more(
    engine: AsyncEngine, client: AsyncClient, roads: FakeRoads
) -> None:
    await _golden(engine, roads)
    weather = (await _plan(client, point=None, lat=ORIGIN_LAT, lon=ORIGIN_LON))["weather"]
    assert weather["status"] == "unavailable"
    assert [weather[k] for k in ("temp_c", "at", "forecast_updated_at", "band")] == [None] * 4
    assert weather["advice"] == []
    assert weather["source"]["name"] == "MET Norway"


async def test_with_no_option_the_weather_is_at_the_origin_now(
    engine: AsyncEngine, client: AsyncClient, forecasts: FakeForecasts
) -> None:
    await _point(engine)
    forecasts.forecast = _hourly(20.0)

    answer = await _plan(client)

    assert answer["options"] == []
    assert forecasts.asked == [(answer["origin"]["lat"], answer["origin"]["lon"])]
    assert answer["weather"]["at"] == "2026-12-17T10:00:00Z"  # 12:00 Athens
    assert answer["weather"]["band"] == "mild"
