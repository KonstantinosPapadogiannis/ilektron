# ruff: noqa: RUF001, RUF002 -- the formula and Greek text, not Latin letters.
"""``POST /api/v1/itineraries/fit``: does a vehicle's charge cover a drive, and if not,
where to stop (M3, features.md §M3, ADR 0028).

1. The vehicle, then the road: OSRM's fastest route with its steps. The route is driven
   up to its first ferry; a crossing ends the fit at the port, with a note.
2. ``E = km × kWh/100 km / 100 × (1 + margin)`` against the energy above the floor
   (``domain/fit/energy.py``). Exact decimals: the brief's golden 48.875 and 61.6 kWh.
3. Short of energy, the stops are the chargers within the corridor of the stretch the
   car can reach, ranked by M2 (``rank_from`` along a line). M2's drive term is the
   detour a stop adds, origin → station → end less origin → end, since the car drives
   the route anyway; a station past the reach is unreachable. Each stop's charge is
   timed from the floor, an upper bound, and says whether the rest then fits.

Without roads there is no fit: a 503, never a straight line.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import ROUND_FLOOR, Decimal
from math import ceil
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.domain.fit.energy import fit, needed_kwh
from ilektron_api.domain.fit.route import Land, Step, cut, land
from ilektron_api.domain.ranking.rank import Leg
from ilektron_api.itineraries.config import FitConfig
from ilektron_api.itineraries.schemas import (
    FerryOut,
    FitAssumption,
    FitOut,
    FitRequest,
    FitSettingsOut,
    FitVehicleOut,
    RouteOut,
    StopOut,
)
from ilektron_api.ranking.config import RankingConfig
from ilektron_api.ranking.roads import Place, RoadsUnavailable
from ilektron_api.ranking.router import (
    Asked,
    Corridor,
    get_ranking_config,
    get_session,
    losses_out,
    rank_from,
)
from ilektron_api.ranking.schemas import (
    DriveOut,
    LocalizedText,
    OriginOut,
    RankOptionOut,
    RoadDataOut,
    SourceOut,
)
from ilektron_api.weather.service import WeatherService, get_weather
from ilektron_common.problem import ProblemError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/itineraries", tags=["itineraries"])

_METRE = Decimal("0.001")
# Every station in reach is ranked, so a stop after which the rest fits is never cut
# by the limit before the stops are ordered.
_EVERY = 100_000
VEHICLE_SQL = text(
    "SELECT id, brand, model, variant, usable_kwh, consumption_kwh_100km, dc_curve_is_default"
    " FROM vehicles WHERE id = :vehicle_id"
)


class RouteRouter(Protocol):
    async def route(self, start: Place, end: Place) -> list[Step] | None: ...

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]: ...

    async def legs_to(self, end: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]: ...


def get_route_router(request: Request) -> RouteRouter:
    roads: RouteRouter = request.app.state.road_router
    return roads


def get_fit_config(request: Request) -> FitConfig:
    config: FitConfig = request.app.state.fit_config
    return config


class _Detours:
    """The road M2 ranks a stop on, along a route: the detour it adds. Keeps both legs
    of each station for the answer; a station past ``reach_m`` has no road."""

    def __init__(self, osrm: RouteRouter, end: Place, direct: Leg, reach_m: float) -> None:
        self._osrm, self._end, self._direct, self._reach_m = osrm, end, direct, reach_m
        self.ahead: dict[str, Leg] = {}
        self.back: dict[str, Leg] = {}

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        ahead, back = await asyncio.gather(
            self._osrm.legs(origin, stops), self._osrm.legs_to(self._end, stops)
        )
        detours: dict[str, Leg | None] = {}
        for key in stops:
            a, b = ahead.get(key), back.get(key)
            if a is None or b is None or a.metres > self._reach_m:
                detours[key] = None
                continue
            self.ahead[key], self.back[key] = a, b
            detours[key] = Leg(
                seconds=max(0.0, a.seconds + b.seconds - self._direct.seconds),
                metres=max(0.0, a.metres + b.metres - self._direct.metres),
            )
        return detours


def _km(metres: float) -> Decimal:
    return (Decimal(str(metres)) / 1000).quantize(_METRE, rounding=ROUND_FLOOR)


def _drive(leg: Leg) -> DriveOut:
    return DriveOut(minutes=ceil(leg.seconds / 60), metres=round(leg.metres))


def _ferry_note(name: str) -> LocalizedText:
    return LocalizedText(
        el=f"Η διαδρομή συνεχίζει με πλοίο ({name}). Ο υπολογισμός σταματά στο λιμάνι:"
        " δεν λογαριάζει φόρτιση στο πλοίο ούτε τη διαδρομή μετά την αποβίβαση.",
        en=f"The route goes on by ferry ({name}). The fit stops at the port: it does not"
        " count charging on board or the drive after landing.",
    )


async def _road(osrm: RouteRouter, start: Place, end: Place) -> Land:
    try:
        steps = await osrm.route(start, end)
    except RoadsUnavailable as exc:
        logger.warning("fit without roads: %s", exc)
        raise ProblemError(
            503,
            "routing_unavailable",
            "Road routing is unavailable",
            detail="The route could not be had; try again shortly.",
        ) from exc
    if steps is None:
        raise ProblemError(422, "no_route", "No road between the origin and the destination")
    return land(steps)


@router.post("/fit", response_model=FitOut)
async def fit_itinerary(
    body: FitRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    osrm: Annotated[RouteRouter, Depends(get_route_router)],
    ranking: Annotated[RankingConfig, Depends(get_ranking_config)],
    config: Annotated[FitConfig, Depends(get_fit_config)],
    weather: Annotated[WeatherService, Depends(get_weather)],
    now: Now,
) -> FitOut:
    soc_min = config.soc_min_pct if body.soc_min is None else body.soc_min
    margin = config.margin_pct if body.margin_pct is None else body.margin_pct
    corridor_km = config.corridor_km if body.corridor_km is None else body.corridor_km
    stop_to = config.stop_soc_to_pct if body.stop_soc_to is None else body.stop_soc_to
    if body.soc_from <= soc_min or stop_to <= soc_min:
        raise ProblemError(
            422,
            "soc_at_floor",
            "soc_from and stop_soc_to must be above soc_min",
            detail=f"soc_min is {soc_min} %.",
        )

    row = (await session.execute(VEHICLE_SQL, {"vehicle_id": body.vehicle_id})).one_or_none()
    await session.close()  # the route can take seconds
    if row is None:
        raise ProblemError(404, "vehicle_not_found", "Vehicle not found")
    usable, consumption = float(row.usable_kwh), float(row.consumption_kwh_100km)

    start = Place(lat=body.origin.lat, lon=body.origin.lon)
    destination = Place(lat=body.destination.lat, lon=body.destination.lon)
    road = await _road(osrm, start, destination)
    end = (
        destination if road.ferry is None else Place(lat=road.ferry.port[1], lon=road.ferry.port[0])
    )

    energy = fit(
        km=Decimal(str(road.metres)) / 1000,
        usable_kwh=usable,
        consumption_kwh_100km=consumption,
        soc_from=body.soc_from,
        soc_min=soc_min,
        margin_pct=margin,
    )

    stops: list[StopOut] | None = None
    considered = excluded = None
    assumptions: list[FitAssumption] = ["departure_now", "average_consumption"]
    if not energy.fits:
        reach_m = float(energy.reach_km) * 1000
        line = cut(road.coordinates, min(1.0, reach_m / road.metres))
        detours = _Detours(osrm, end, Leg(road.seconds, road.metres), reach_m)
        asked = Asked(
            vehicle_id=body.vehicle_id,
            soc_from=soc_min,
            soc_to=stop_to,
            radius_km=corridor_km,
            limit=_EVERY,  # ordered below, then cut to body.limit
        )
        geojson = json.dumps({"type": "LineString", "coordinates": [list(p) for p in line]})
        ranked = await rank_from(session, detours, ranking, now, Corridor(start, geojson), asked)
        answer = ranked.answer
        stored = Decimal(str(usable)) * (stop_to - soc_min) / 100
        every = [
            _stop(o, detours.ahead[o.station.id], detours.back[o.station.id], now, stored,
                  consumption, margin)
            for o in answer.options
        ]  # fmt: skip
        # A stop after which the rest fits comes first; M2's order holds within each.
        every.sort(key=lambda stop: not stop.then_fits)
        stops = [
            stop.model_copy(update={"rank": n})
            for n, stop in enumerate(every[: body.limit], start=1)
        ]
        considered, excluded = answer.stations_considered, answer.excluded
        assumptions += ["stop_charge_from_soc_min", "leaves_when_charged", "reliability_not_priced"]
        if "dc_curve_estimated" in answer.assumptions:
            assumptions.append("dc_curve_estimated")

    at_stop = None
    if stops:
        first = stops[0]
        at_stop = await weather.at(first.station.lat, first.station.lon, first.arrive_at, now)

    return FitOut(
        vehicle=FitVehicleOut(
            id=row.id,
            brand=row.brand,
            model=row.model,
            variant=row.variant,
            usable_kwh=usable,
            consumption_kwh_100km=consumption,
            dc_curve_is_default=row.dc_curve_is_default,
        ),
        origin=OriginOut(lat=start.lat, lon=start.lon),
        destination=OriginOut(lat=destination.lat, lon=destination.lon),
        departure_at=now,
        route=RouteOut(
            km=_km(road.metres),
            minutes=ceil(road.seconds / 60),
            ends_at="destination" if road.ferry is None else "port",
        ),
        ferry=(
            None
            if road.ferry is None
            else FerryOut(
                name=road.ferry.name,
                port=OriginOut(lat=end.lat, lon=end.lon),
                km=_km(road.ferry.metres),
            )
        ),
        note=None if road.ferry is None else _ferry_note(road.ferry.name),
        soc_from=body.soc_from,
        settings=FitSettingsOut(
            soc_min=soc_min,
            margin_pct=margin,
            corridor_km=corridor_km,
            corridor_source=SourceOut.model_validate(config.corridor_source.model_dump()),
            stop_soc_to=stop_to,
        ),
        needed_kwh=energy.needed_kwh,
        available_kwh=energy.available_kwh,
        fits=energy.fits,
        shortfall_kwh=energy.shortfall_kwh,
        reach_km=energy.reach_km,
        arrival_soc=energy.arrival_soc,
        stops=stops,
        stations_considered=considered,
        excluded=excluded,
        assumptions=assumptions,
        losses=losses_out(ranking),
        road_data=RoadDataOut.model_validate(ranking.road_data.model_dump()),
        weather=at_stop,
    )


def _stop(
    option: RankOptionOut,
    ahead: Leg,
    back: Leg,
    now: datetime,
    stored: Decimal,
    consumption: float,
    margin: int,
) -> StopOut:
    then_km = Decimal(str(back.metres)) / 1000
    return StopOut(
        rank=option.rank,
        station=option.station,
        connector=option.connector,
        from_start=_drive(ahead),
        detour=option.drive,
        arrive_at=now + timedelta(seconds=ahead.seconds),
        wait_minutes=option.wait_minutes,
        charge=option.charge,
        opening=option.opening,
        price=option.price,
        money_eur=option.money_eur,
        cost_eur=option.cost_eur,
        then_km=_km(back.metres),
        then_fits=needed_kwh(then_km, consumption, margin) <= stored,
    )
