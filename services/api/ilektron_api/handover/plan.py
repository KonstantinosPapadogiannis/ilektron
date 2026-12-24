"""``POST /api/v1/handover/plan``: the chargers to stop at around a handover point, or
around the driver, for a vehicle and a charge (Φ4-T4, features.md §M2).

The plan is the rank from the point (ADR 0026), with the point's own coordinates as the
origin: it weighs time as ``config/ranking.yaml`` does and offers public chargers only.
A vehicle without a DC port, or without DC figures, is offered AC only, with a DC
plan of ``no_port`` or ``no_curve`` (ADR 0024): no power is assumed. The answer adds
how far the charge takes the car, at the vehicle's average consumption, rounded down
so it never promises a kilometre the figure does not give.
"""

from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.handover.schemas import HandoverPlanOut, PlanOriginOut, PlanRequest
from ilektron_api.ranking.config import RankingConfig
from ilektron_api.ranking.roads import Place, RoadRouter
from ilektron_api.ranking.router import (
    Asked,
    get_ranking_config,
    get_road_router,
    get_session,
    rank_from,
)
from ilektron_api.weather.service import WeatherService, get_weather

router = APIRouter(prefix="/v1/handover", tags=["handover"])


def range_added_km(
    usable_kwh: float, soc_from: int, soc_to: int, consumption_kwh_100km: float
) -> int:
    """The kilometres the stored energy drives at ``consumption_kwh_100km``, rounded down."""
    stored = Decimal(str(usable_kwh)) * (soc_to - soc_from) / 100
    km = stored * 100 / Decimal(str(consumption_kwh_100km))
    return int(km.to_integral_value(rounding=ROUND_FLOOR))


@router.post("/plan", response_model=HandoverPlanOut)
async def plan_handover(
    body: PlanRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    roads: Annotated[RoadRouter, Depends(get_road_router)],
    config: Annotated[RankingConfig, Depends(get_ranking_config)],
    weather: Annotated[WeatherService, Depends(get_weather)],
    now: Now,
) -> HandoverPlanOut:
    origin: Place | str
    if body.point is not None:
        origin = body.point
    else:
        assert body.lat is not None and body.lon is not None  # PlanRequest checks it
        origin = Place(lat=body.lat, lon=body.lon)
    asked = Asked(
        vehicle_id=body.vehicle_id,
        soc_from=body.soc_from,
        soc_to=body.soc_to,
        radius_km=body.radius_km,
        limit=body.limit,
    )
    ranked = await rank_from(session, roads, config, now, origin, asked)
    answer = ranked.answer
    if answer.options:
        first = answer.options[0]
        at = await weather.at(first.station.lat, first.station.lon, first.arrive_at, now)
    else:
        at = await weather.at(answer.origin.lat, answer.origin.lon, now, now)
    return HandoverPlanOut.model_validate(
        {
            **dict(answer),
            "origin": PlanOriginOut(point=body.point, lat=answer.origin.lat, lon=answer.origin.lon),
            "range_added_km": range_added_km(
                answer.vehicle.usable_kwh,
                body.soc_from,
                body.soc_to,
                ranked.consumption_kwh_100km,
            ),
            "weather": at,
        }
    )
