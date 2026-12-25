"""``POST /api/v1/stations/rank`` (features.md §M2, ADR 0026), and the ranking that
``POST /api/v1/handover/plan`` runs from a handover point (Φ4-T4).

One statement (ADR 0019) reads the vehicle, the origin (the request's coordinates or a
handover point's), the visible locations with a live EVSE within the radius of it, their
live connectors and the tariffs those carry. Each EVSE's status is its
effective status (N1, ``stations.staleness``), as everywhere else on the read path. The
domain then screens the stations, OSRM gives the roads to the ones worth driving to, in
one table request, and the domain prices and orders them.

Nothing is guessed. A vehicle without DC figures gets AC options and a DC plan of
``no_curve`` (ADR 0024); a connector without a tariff in euros has no price; a busy or
unknown connector has no wait. Without roads there is no ranking: a 503, since a
ranking by straight line is not what M2 promises.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.domain.ranking.charging import Vehicle, plan_reasons
from ilektron_api.domain.ranking.hours import WeeklyHours, weekly_hours
from ilektron_api.domain.ranking.rank import (
    Leg,
    Option,
    Plug,
    Query,
    Ranking,
    Site,
    Weights,
    rank,
    screen,
)
from ilektron_api.doubts import doubt_column
from ilektron_api.ranking.config import RankingConfig
from ilektron_api.ranking.roads import Place, RoadRouter, RoadsUnavailable
from ilektron_api.ranking.schemas import (
    Assumption,
    ChargeOut,
    DriveOut,
    ExcludedOut,
    ExplanationOut,
    HoursPeriodOut,
    LocalizedText,
    LossBandOut,
    LossesOut,
    OriginOut,
    PlansOut,
    PriceOut,
    RankConnectorOut,
    RankOptionOut,
    RankOut,
    RankRequest,
    RankStationOut,
    RankVehicleOut,
    RoadDataOut,
    SourceOut,
    StationHoursOut,
    WeightsOut,
)
from ilektron_api.stations.router import SOCKET_LABELS
from ilektron_api.stations.staleness import effective_status
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/stations", tags=["stations"])

SOCKET_STANDARDS: Mapping[str, str] = {label: std for std, label in SOCKET_LABELS.items()}
ASSUMPTIONS: tuple[Assumption, ...] = (
    "departure_now",
    "soc_from_at_plug_in",
    "leaves_when_charged",
    "reliability_not_priced",
)
_CENTS = Decimal("0.01")

# The location set is the home page's (a visible location with a live EVSE); a
# location's plugs are its live EVSEs' live connectors, each with its current tariffs
# by position. Without the vehicle, or without the point, the select still returns its
# one row, empty, and says which of the two it lacks.
_RANK_SQL = """
    WITH origin AS (
        {origin}
    ),
    vehicle AS (
        SELECT v.id, v.brand, v.model, v.variant, v.usable_kwh, v.consumption_kwh_100km,
               v.obc_kw, v.ac_phases, v.ac_ports, v.dc_max_kw, v.dc_ports, v.dc_curve,
               v.dc_curve_is_default
        FROM vehicles v
        WHERE v.id = :vehicle_id
    ),
    sites AS (
        SELECT l.id, l.name, l.address, l.city,
               ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon,
               b.display_name AS brand, l.time_zone, l.opening_times,
               oh.last_change_at AS operator_last_change_at,
               {doubt} AS doubt
        FROM locations l
        CROSS JOIN origin o
        LEFT JOIN brands b ON b.id = l.brand_id
        LEFT JOIN operator_heartbeats oh ON oh.operator_id = l.operator_id
        WHERE EXISTS (SELECT FROM vehicle)
          AND l.publish AND NOT l.is_test AND l.removed_at IS NULL
          AND ST_DWithin(l.geom, o.g, :radius_m)
          AND EXISTS (
              SELECT FROM evses e WHERE e.location_id = l.id AND e.removed_at IS NULL
          )
    ),
    plugs AS (
        SELECT e.location_id, c.id AS connector_id, e.id AS evse_id, c.standard,
               c.power_type, c.kw, e.status, e.parking_restrictions,
               COALESCE(
                   (SELECT array_agg(ct.tariff_id ORDER BY ct.position)
                    FROM connector_tariffs ct
                    WHERE ct.connector_id = c.id),
                   '{}'
               ) AS tariff_ids
        FROM sites s
        JOIN evses e ON e.location_id = s.id AND e.removed_at IS NULL
        JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
    ),
    used AS (
        SELECT t.id, t.currency, t.type, t.elements,
               t.raw -> 'min_price' AS min_price, t.raw -> 'max_price' AS max_price
        FROM tariffs t
        WHERE t.id IN (SELECT unnest(p.tariff_ids) FROM plugs p)
    )
    SELECT
        (SELECT jsonb_build_object('lat', ST_Y(o.at::geometry), 'lon', ST_X(o.at::geometry))
         FROM origin o) AS origin,
        (SELECT to_jsonb(v) FROM vehicle v) AS vehicle,
        (SELECT COALESCE(jsonb_agg(to_jsonb(s) ORDER BY s.id), '[]') FROM sites s) AS sites,
        (SELECT COALESCE(jsonb_agg(to_jsonb(p) ORDER BY p.evse_id, p.connector_id), '[]')
         FROM plugs p) AS plugs,
        (SELECT COALESCE(jsonb_object_agg(u.id, to_jsonb(u) - 'id'), '{}') FROM used u)
            AS tariffs
"""
# The origin is two things: g, the area the stations are within radius_m of, and at,
# where the roads start. Around a place they are the same point; along a route (M3), g
# is the route's line.
AT_COORDINATES = (
    "SELECT pt AS g, pt AS at"
    " FROM (SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography AS pt) o"
)
AT_POINT = "SELECT p.geom AS g, p.geom AS at FROM handover_points p WHERE p.slug = :point"
ALONG_LINE = (
    "SELECT ST_SetSRID(ST_GeomFromGeoJSON(:line), 4326)::geography AS g,"
    " ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography AS at"
)
_WITH_DOUBT = _RANK_SQL.replace("{doubt}", doubt_column("l.id"))
RANK_SQL = text(_WITH_DOUBT.replace("{origin}", AT_COORDINATES))
RANK_FROM_POINT_SQL = text(_WITH_DOUBT.replace("{origin}", AT_POINT))
RANK_ALONG_SQL = text(_WITH_DOUBT.replace("{origin}", ALONG_LINE))


@dataclass(frozen=True)
class Corridor:
    """Stations within the radius of a line (GeoJSON LineString), with the roads from
    ``start`` (M3, ADR 0028)."""

    start: Place
    line: str


@dataclass(frozen=True)
class Asked:
    """What a ranking is asked, by either endpoint; a weight left out is the one
    ``config/ranking.yaml`` sets."""

    vehicle_id: UUID
    soc_from: int
    soc_to: int
    radius_km: int
    limit: int
    sockets: frozenset[str] | None = None
    public_only: bool = True
    vot_eur_h: Decimal | None = None
    detour_eur_km: Decimal | None = None


@dataclass(frozen=True)
class Ranked:
    answer: RankOut
    consumption_kwh_100km: float


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


def get_road_router(request: Request) -> RoadRouter:
    router: RoadRouter = request.app.state.road_router
    return router


def get_ranking_config(request: Request) -> RankingConfig:
    config: RankingConfig = request.app.state.ranking_config
    return config


def _number(value: Any) -> float | None:
    return None if value is None else float(value)


def _vehicle(v: Mapping[str, Any]) -> Vehicle:
    curve = v["dc_curve"]
    return Vehicle(
        usable_kwh=float(v["usable_kwh"]),
        obc_kw=_number(v["obc_kw"]),
        ac_phases=v["ac_phases"],
        ac_ports=tuple(v["ac_ports"] or ()),
        dc_ports=tuple(v["dc_ports"] or ()),
        dc_max_kw=_number(v["dc_max_kw"]),
        dc_curve=(
            tuple(sorted((float(p["soc"]), float(p["kw"])) for p in curve)) if curve else None
        ),
    )


def _sites(
    rows: Sequence[Mapping[str, Any]], plugs: Sequence[Mapping[str, Any]], now: datetime
) -> list[Site]:
    changed = {
        r["id"]: (
            None
            if r["operator_last_change_at"] is None
            else datetime.fromisoformat(r["operator_last_change_at"])
        )
        for r in rows
    }
    by_site: dict[str, list[Plug]] = {r["id"]: [] for r in rows}
    for p in plugs:
        location = p["location_id"]
        status = effective_status(p["status"], changed[location], now)
        by_site[location].append(
            Plug(
                connector_id=p["connector_id"],
                evse_id=p["evse_id"],
                standard=p["standard"],
                power_type=p["power_type"],
                kw=_number(p["kw"]),
                status=status.status,
                stale=status.stale,
                parking_restrictions=tuple(p["parking_restrictions"] or ()),
                tariff_ids=tuple(p["tariff_ids"]),
            )
        )
    return [
        Site(
            id=r["id"],
            name=r["name"],
            address=r["address"],
            city=r["city"],
            lat=float(r["lat"]),
            lon=float(r["lon"]),
            brand=r["brand"],
            time_zone=r["time_zone"],
            opening_times=r["opening_times"],
            plugs=tuple(by_site[r["id"]]),
            doubt=r["doubt"],
        )
        for r in rows
    ]


def _tariffs(rows: Mapping[str, Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """The tariffs as M1 reads them, as ``/cost/estimate`` passes them: the registry's
    minimum and maximum price only where the tariff has one."""
    tariffs: dict[int, dict[str, Any]] = {}
    for key, row in rows.items():
        tariff = {"currency": row["currency"], "type": row["type"], "elements": row["elements"]}
        for bound in ("min_price", "max_price"):
            if row[bound] is not None:
                tariff[bound] = row[bound]
        tariffs[int(key)] = tariff
    return tariffs


def _weights(asked: Asked, config: RankingConfig) -> Weights:
    vot, detour = asked.vot_eur_h, asked.detour_eur_km
    return Weights(
        vot_eur_h=config.weights.vot_eur_h if vot is None else vot,
        detour_eur_km=config.weights.detour_eur_km if detour is None else detour,
    )


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def _hours(week: WeeklyHours | None) -> StationHoursOut | None:
    if week is None:
        return None
    return StationHoursOut(
        always=week.always,
        regular=[HoursPeriodOut(weekday=p.weekday, begin=p.begin, end=p.end) for p in week.regular],
    )


def _option(position: int, option: Option) -> RankOptionOut:
    site, plug, planned = option.site, option.plug, option.charge
    price = option.price
    return RankOptionOut(
        rank=position,
        station=RankStationOut(
            id=site.id,
            name=site.name,
            brand=site.brand,
            address=site.address,
            city=site.city,
            lat=site.lat,
            lon=site.lon,
            hours=_hours(weekly_hours(site.opening_times)),
            # The screen leaves every station whose point is in doubt out of the options.
            doubt="address" if site.doubt == "address" else None,
        ),
        connector=RankConnectorOut(
            id=plug.connector_id,
            evse_id=plug.evse_id,
            socket=SOCKET_LABELS.get(plug.standard, plug.standard),
            standard=plug.standard,
            current=planned.current,
            # A connector without a rating has no plan, so it never makes an option.
            kw=plug.kw if plug.kw is not None else planned.kw,
            status=plug.status,
            stale=plug.stale,
        ),
        drive=DriveOut(minutes=option.drive_minutes, metres=option.drive_metres),
        wait_minutes=option.wait_minutes,
        charge=ChargeOut(
            minutes=option.charge_minutes,
            kw=round(planned.kw, 1),
            kwh_billed=round(planned.kwh_billed, 3),
            loss=planned.loss,
        ),
        minutes=option.minutes,
        arrive_at=option.arrive_at,
        opening="open" if option.opening == "open" else "unknown",
        price=(
            None
            if price is None
            else PriceOut(
                low=price.low_eur,
                high=price.high_eur,
                currency="EUR",
                tariffs=price.tariffs,
                vat_declared=price.vat_declared,
            )
        ),
        money_eur=None if option.money_eur is None else _cents(option.money_eur),
        cost_eur=option.cost_eur,
    )


def _explanation(ranking: Ranking) -> ExplanationOut | None:
    e = ranking.explanation
    if e is None:
        return None
    return ExplanationOut(
        kind=e.kind,
        extra_cost_eur=e.extra_cost_eur,
        minutes_saved=e.minutes_saved,
        vot_eur_h=e.vot_eur_h,
        time_value_eur=e.time_value_eur,
        gain_eur=e.gain_eur,
        text=LocalizedText(el=e.text["el"], en=e.text["en"]),
    )


def losses_out(config: RankingConfig) -> LossesOut:
    losses = config.losses
    return LossesOut(
        ac=[LossBandOut(from_kw=band.from_kw, fraction=band.fraction) for band in losses.ac],
        dc=losses.dc.fraction,
        source=SourceOut.model_validate(losses.source.model_dump()),
    )


async def rank_from(
    session: AsyncSession,
    roads: RoadRouter,
    config: RankingConfig,
    now: datetime,
    origin: Place | str | Corridor,
    asked: Asked,
) -> Ranked:
    """The ranking around ``origin``: coordinates, a handover point's id, or a corridor."""
    params: dict[str, Any] = {
        "vehicle_id": asked.vehicle_id,
        "radius_m": asked.radius_km * 1000.0,
    }
    if isinstance(origin, str):
        statement = RANK_FROM_POINT_SQL
        params["point"] = origin
    elif isinstance(origin, Corridor):
        statement = RANK_ALONG_SQL
        params.update(lat=origin.start.lat, lon=origin.start.lon, line=origin.line)
    else:
        statement = RANK_SQL
        params.update(lat=origin.lat, lon=origin.lon)
    row = (await session.execute(statement, params)).one()
    # The roads can take seconds; the pool's connection is not held while they do.
    await session.close()
    v = row.vehicle
    if v is None:
        raise ProblemError(404, "vehicle_not_found", "Vehicle not found")
    if row.origin is None:
        raise ProblemError(404, "point_not_found", "Handover point not found")
    start = (
        origin
        if isinstance(origin, Place)
        else origin.start
        if isinstance(origin, Corridor)
        else Place(lat=float(row.origin["lat"]), lon=float(row.origin["lon"]))
    )

    vehicle = _vehicle(v)
    query = Query(
        vehicle=vehicle,
        soc_from=asked.soc_from,
        soc_to=asked.soc_to,
        departure_at=now,
        weights=_weights(asked, config),
        losses=config.losses.to_losses(),
        sockets=asked.sockets,
        public_only=asked.public_only,
        limit=asked.limit,
    )
    screened = screen(_sites(row.sites, row.plugs, now), query)
    legs: Mapping[str, Leg | None] = {}
    if screened.candidates:
        stops = {c.site.id: Place(lat=c.site.lat, lon=c.site.lon) for c in screened.candidates}
        try:
            legs = await roads.legs(start, stops)
        except RoadsUnavailable as exc:
            # The message names the failure, never the URL: that carries the origin.
            logger.warning("ranking without roads: %s", exc)
            raise ProblemError(
                503,
                "routing_unavailable",
                "Road routing is unavailable",
                detail="The roads to the stations could not be had; try again shortly.",
            ) from exc
    ranking = rank(screened, legs, _tariffs(row.tariffs), query)

    reasons = plan_reasons(vehicle)
    assumptions = list(ASSUMPTIONS)
    if v["dc_curve_is_default"] and reasons["DC"] is None:
        assumptions.append("dc_curve_estimated")
    excluded = ranking.excluded
    answer = RankOut(
        vehicle=RankVehicleOut(
            id=v["id"],
            brand=v["brand"],
            model=v["model"],
            variant=v["variant"],
            usable_kwh=vehicle.usable_kwh,
            dc_curve_is_default=v["dc_curve_is_default"],
        ),
        origin=OriginOut(lat=start.lat, lon=start.lon),
        departure_at=now,
        soc_from=asked.soc_from,
        soc_to=asked.soc_to,
        radius_km=asked.radius_km,
        energy_kwh=round(vehicle.usable_kwh * (asked.soc_to - asked.soc_from) / 100, 2),
        plans=PlansOut(ac=reasons["AC"], dc=reasons["DC"]),
        weights=WeightsOut(
            vot_eur_h=query.weights.vot_eur_h, detour_eur_km=query.weights.detour_eur_km
        ),
        stations_considered=ranking.considered,
        excluded=ExcludedOut(
            incompatible=excluded["incompatible"],
            out_of_service=excluded["out_of_service"],
            restricted=excluded["restricted"],
            position_doubt=excluded["position_doubt"],
            unreachable=excluded["unreachable"],
            closed=excluded["closed"],
        ),
        options=[_option(n, option) for n, option in enumerate(ranking.options, start=1)],
        explanation=_explanation(ranking),
        assumptions=assumptions,
        losses=losses_out(config),
        road_data=RoadDataOut.model_validate(config.road_data.model_dump()),
    )
    return Ranked(answer=answer, consumption_kwh_100km=float(v["consumption_kwh_100km"]))


@router.post("/rank", response_model=RankOut)
async def rank_stations(
    body: RankRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    roads: Annotated[RoadRouter, Depends(get_road_router)],
    config: Annotated[RankingConfig, Depends(get_ranking_config)],
    now: Now,
) -> RankOut:
    weights = body.weights
    asked = Asked(
        vehicle_id=body.vehicle_id,
        soc_from=body.soc_from,
        soc_to=body.soc_to,
        radius_km=body.radius_km,
        limit=body.limit,
        sockets=(
            None if body.sockets is None else frozenset(SOCKET_STANDARDS[s] for s in body.sockets)
        ),
        public_only=body.public_only,
        vot_eur_h=None if weights is None else weights.vot_eur_h,
        detour_eur_km=None if weights is None else weights.detour_eur_km,
    )
    origin = Place(lat=body.lat, lon=body.lon)
    return (await rank_from(session, roads, config, now, origin, asked)).answer
