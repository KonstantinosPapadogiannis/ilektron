"""``GET /api/v1/handover/points`` and ``/points/{id}`` (plan §2.4, Φ4-T2, ADR 0025).

The handover points come from ``config/handover_points.yaml``, which the worker loads
into ``handover_points``, in the file's order. Each one carries the stations within
``radius_km`` of it, counted as the home page's summary counts them: a station is a
visible location with a live EVSE, DC means a live DC connector, and 50 kW or more is
the strongest live DC connector's power, so a connector of unknown power is DC but not
50 kW. One thing the summary counts and this does not: a station whose point was found
by hand not to be where it is (ADR 0033), since it is not within the radius at all.
Distances are on the WGS84 spheroid (``ST_DWithin`` on geography), so the GiST
index on ``locations.geom`` does the work.

Each request is one statement (ADR 0019). The list is the same for every visitor, so it
is computed at most once a minute per radius (ADR 0015, as ``/stations/summary``); one
point is not cached, since only its own page asks for it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from functools import cache
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.cache import ResponseCache
from ilektron_api.clock import Now
from ilektron_api.doubts import no_position_doubt
from ilektron_api.handover.schemas import (
    POINT_ID,
    POINT_ID_MAX,
    HandoverPointList,
    HandoverPointOut,
)
from ilektron_api.stations.router import DC_50KW
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/handover", tags=["handover"])

# The board on the home page asks for 10 km (BOARD_RADIUS_KM in apps/web).
DEFAULT_RADIUS_KM = 10
MAX_RADIUS_KM = 50
CACHE_TTL = timedelta(seconds=60)

RadiusKm = Annotated[
    int,
    Query(
        ge=1,
        le=MAX_RADIUS_KM,
        description="Count the stations within this many kilometres of each point.",
    ),
]

# One row per point. The lateral subquery is an aggregate without GROUP BY, so a point
# with no station near it still gets its row, with zeros.
_POINTS_SQL = f"""
    SELECT p.slug, p.name_el, p.name_en, p.kind, p.source,
           ST_Y(p.geom::geometry) AS lat, ST_X(p.geom::geometry) AS lon,
           s.stations, s.dc_stations, s.dc_50kw_plus
    FROM handover_points p
    CROSS JOIN LATERAL (
        SELECT count(*) AS stations,
               count(*) FILTER (WHERE st.has_dc) AS dc_stations,
               count(*) FILTER (WHERE st.max_dc_kw >= :dc_50) AS dc_50kw_plus
        FROM (
            SELECT bool_or(c.power_type = 'DC') AS has_dc,
                   max(c.kw) FILTER (WHERE c.power_type = 'DC') AS max_dc_kw
            FROM locations l
            JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
            LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
            WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
              AND ST_DWithin(l.geom, p.geom, :radius_m)
              AND {no_position_doubt("l.id")}
            GROUP BY l.id
        ) st
    ) s
    {{where}}
    ORDER BY p.position
"""  # noqa: S608 (a fixed fragment; the values are bound)
ALL_POINTS = text(_POINTS_SQL.format(where=""))
ONE_POINT = text(_POINTS_SQL.format(where="WHERE p.slug = :slug"))


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@cache
def _points_cache(radius_km: int) -> ResponseCache[HandoverPointList]:
    # At most MAX_RADIUS_KM of them, since the radius is validated first.
    return ResponseCache(f"cache:handover:points:{radius_km}", HandoverPointList, CACHE_TTL)


def _params(radius_km: int) -> dict[str, float]:
    return {"radius_m": radius_km * 1000.0, "dc_50": DC_50KW}


def _point(r: RowMapping) -> HandoverPointOut:
    return HandoverPointOut(
        id=r["slug"],
        name=r["name_el"],
        name_en=r["name_en"],
        kind=r["kind"],
        lat=r["lat"],
        lon=r["lon"],
        source=r["source"],
        stations=r["stations"],
        dc_stations=r["dc_stations"],
        dc_50kw_plus=r["dc_50kw_plus"],
    )


@router.get("/points", response_model=list[HandoverPointOut])
async def list_points(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    now: Now,
    radius_km: RadiusKm = DEFAULT_RADIUS_KM,
) -> list[HandoverPointOut]:
    redis = request.app.state.redis
    points_cache = _points_cache(radius_km)
    cached = await points_cache.get(redis, now)
    if cached is not None:
        body, age = cached
        response.headers["Age"] = str(age)  # RFC 9111 §5.1
        return body.root
    result = await session.execute(ALL_POINTS, _params(radius_km))
    body = HandoverPointList([_point(r) for r in result.mappings()])
    await points_cache.put(redis, body, now)
    return body.root


@router.get("/points/{point_id}", response_model=HandoverPointOut)
async def get_point(
    point_id: Annotated[
        str, Path(pattern=POINT_ID, max_length=POINT_ID_MAX, description="The slug.")
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    radius_km: RadiusKm = DEFAULT_RADIUS_KM,
) -> HandoverPointOut:
    result = await session.execute(ONE_POINT, {**_params(radius_km), "slug": point_id})
    row = result.mappings().first()
    if row is None:
        raise ProblemError(
            404,
            "not_found",
            "Handover point not found",
            instance=f"/v1/handover/points/{point_id}",
        )
    return _point(row)
