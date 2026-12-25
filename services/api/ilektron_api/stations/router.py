"""``GET /api/v1/stations`` and ``/stations/{id}`` (ADR 0012).

Every EVSE's ``effective_status`` comes from ``staleness.effective_status`` and its
operator's ``operator_heartbeats`` row, here and in the rank (``ranking/router.py``) --
the N1 rule's one implementation on the read path. Nothing downstream (the "available
now" filter, the frontend, later MCP tools) is allowed to read the raw ``status``
instead.

The list takes a place as ``near=lon,lat`` with ``radius_km``, or as ``bbox``; either
only narrows the list, whose order and cursor stay those of the whole list.

``GET /stations/geo`` (plan 2.4, pulled forward from its listed Φ3 slot into Φ1-T6) is
the map's one request: a compact GeoJSON FeatureCollection over the same ``locations``,
deliberately without the per-EVSE/connector payload ``/stations`` carries -- the map
draws pins, it does not need tariffs or live status to do that.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.bounds import MAX_LAT, MAX_LON, MIN_LAT, MIN_LON
from ilektron_api.cache import ResponseCache
from ilektron_api.clock import Now
from ilektron_api.doubts import doubt_column
from ilektron_api.etag import etag_of, none_match
from ilektron_api.stations.cursor import (
    InvalidCursor,
    decode_cursor,
    decode_history_cursor,
    encode_cursor,
    encode_history_cursor,
)
from ilektron_api.stations.schemas import (
    ConnectorOut,
    ConnectorTariffOut,
    EvseOut,
    GeoFeature,
    GeoFeatureCollection,
    GeoPoint,
    GeoProperties,
    PowerfulStationOut,
    SocketCountOut,
    StationHistoryOut,
    StationOut,
    StationPage,
    StationTariffsOut,
    StatusEventOut,
    SummaryAddressOut,
    SummaryOut,
)
from ilektron_api.stations.staleness import effective_status
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/stations", tags=["stations"])

DEFAULT_LIMIT = 25
MAX_LIMIT = 100
NEAR_RADIUS_KM = 10
MAX_NEAR_RADIUS_KM = 50
MOST_POWERFUL_LIMIT = 5
# DC power thresholds for the Drivers section's "fast charger" facts (plan Φ5).
DC_50KW = 50
DC_150KW = 150

# The home page's numbers are the same for every visitor, so they are computed at most
# once a minute (ADR 0015). They count effective_status as of when they were computed:
# after 07:00, or once an operator passes two quiet hours by day, the summary can trail
# N1 by up to that minute (nothing changes at 23:00, ADR 0031). The station endpoints
# themselves are never cached.
SUMMARY_CACHE = ResponseCache("cache:stations:summary", SummaryOut, ttl=timedelta(seconds=60))

# OCPI 2.2 Annex connector `standard` values -> the frontend's SocketCode literal.
# A closed, versioned enum (no new values appear without an OCPI/schema change), so this
# is a renaming, not data invented -- `ConnectorOut.standard` elsewhere stays the raw value.
SOCKET_LABELS: dict[str, str] = {
    "IEC_62196_T2": "T2",
    "IEC_62196_T2_COMBO": "T2_COMBO",
    "CHADEMO": "CHADEMO",
    "DOMESTIC_F": "DOMESTIC_F",
}

_STATION_COLUMNS = f"""
    l.id, l.name, l.address, l.city, l.country,
    ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon,
    b.display_name AS brand, l.last_updated, {doubt_column("l.id")} AS doubt,
    e.id AS evse_id, e.status AS evse_status, e.last_updated AS evse_last_updated,
    oh.last_change_at AS operator_last_change_at,
    c.id AS connector_id, c.standard, c.power_type, c.kw
"""

_STATION_JOINS = """
    FROM locations l
    LEFT JOIN brands b ON b.id = l.brand_id
    LEFT JOIN operator_heartbeats oh ON oh.operator_id = l.operator_id
    JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
    LEFT JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
    WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
"""

_BBOX_CLAUSE = " AND l.geom && ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)"
_NEAR_CLAUSE = (
    " AND ST_DWithin(l.geom,"
    " ST_SetSRID(ST_MakePoint(:near_lon, :near_lat), 4326)::geography, :radius_m)"
)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


def _rows_to_stations(rows: Sequence[Row[Any]], now: datetime) -> list[StationOut]:
    stations: dict[str, StationOut] = {}
    for row in rows:
        station = stations.get(row.id)
        if station is None:
            station = StationOut(
                id=row.id,
                name=row.name,
                address=row.address,
                city=row.city,
                country=row.country,
                lat=row.lat,
                lon=row.lon,
                brand=row.brand,
                operator_name=None,
                doubt=row.doubt,
                evses=[],
            )
            stations[row.id] = station

        if not any(e.id == row.evse_id for e in station.evses):
            es = effective_status(row.evse_status, row.operator_last_change_at, now)
            station.evses.append(
                EvseOut(
                    id=row.evse_id,
                    status=row.evse_status,
                    effective_status=es.status,
                    stale=es.stale,
                    last_updated=row.evse_last_updated,
                    connectors=[],
                )
            )

        if row.connector_id is not None:
            evse_out = next(e for e in station.evses if e.id == row.evse_id)
            if not any(c.id == row.connector_id for c in evse_out.connectors):
                evse_out.connectors.append(
                    ConnectorOut(
                        id=row.connector_id,
                        standard=row.standard,
                        power_type=row.power_type,
                        kw=row.kw,
                    )
                )
    return list(stations.values())


@router.get("", response_model=StationPage)
async def list_stations(
    session: Annotated[AsyncSession, Depends(get_session)],
    now: Now,
    status: Literal["available"] | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    cursor: str | None = None,
    near: str | None = Query(
        None,
        description="lon,lat inside Greece: only the stations within radius_km of it.",
        examples=["23.7275,37.9838"],
    ),
    radius_km: int | None = Query(
        None,
        ge=1,
        le=MAX_NEAR_RADIUS_KM,
        description=f"Kilometres from near; {NEAR_RADIUS_KM} when left out.",
    ),
    bbox: str | None = Query(
        None,
        description="min_lon,min_lat,max_lon,max_lat: only the stations inside it.",
    ),
) -> StationPage:
    if near is not None and bbox is not None:
        raise ProblemError(400, "near_and_bbox", "Send near or bbox, not both")
    if radius_km is not None and near is None:
        raise ProblemError(
            400,
            "radius_without_near",
            "radius_km needs near",
            detail="radius_km is the distance from near; send near with it.",
        )
    params: dict[str, Any] = {}
    clauses: list[str] = []
    if near is not None:
        near_lon, near_lat = _parse_near(near)
        clauses.append(_NEAR_CLAUSE)
        radius = NEAR_RADIUS_KM if radius_km is None else radius_km
        params.update(near_lon=near_lon, near_lat=near_lat, radius_m=1000 * radius)
    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = _parse_bbox(bbox)
        clauses.append(_BBOX_CLAUSE)
        params.update(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)
    if cursor is not None:
        try:
            cursor_last_updated, cursor_id = decode_cursor(cursor)
        except InvalidCursor as exc:
            raise ProblemError(400, "invalid_cursor", "Invalid cursor") from exc
        clauses.append(" AND (l.last_updated, l.id) < (:cursor_last_updated, :cursor_id)")
        params["cursor_last_updated"] = cursor_last_updated
        params["cursor_id"] = cursor_id
    where_extra = "".join(clauses)

    # One statement: `ids` takes one location more than the page holds, to know whether
    # a next page exists, and the select returns every EVSE/connector row of the page.
    rows = (
        await session.execute(
            text(
                f"""
                WITH ids AS (
                    SELECT DISTINCT l.id, l.last_updated
                    {_STATION_JOINS}
                    {where_extra}
                    ORDER BY l.last_updated DESC, l.id DESC
                    LIMIT :fetch_limit
                ),
                page AS (
                    SELECT id FROM ids ORDER BY last_updated DESC, id DESC LIMIT :limit
                )
                SELECT {_STATION_COLUMNS},
                       (SELECT count(*) FROM ids) > :limit AS has_more
                {_STATION_JOINS}
                AND l.id IN (SELECT id FROM page)
                ORDER BY l.last_updated DESC, l.id DESC, e.id, c.id
                """  # noqa: S608 (where_extra joins the fixed clauses above; values are bound)
            ),
            {**params, "limit": limit, "fetch_limit": limit + 1},
        )
    ).all()
    if not rows:
        return StationPage(items=[], next_cursor=None)

    # The last row belongs to the page's last station.
    next_cursor = encode_cursor(rows[-1].last_updated, rows[-1].id) if rows[0].has_more else None
    stations = _rows_to_stations(rows, now)
    if status == "available":
        stations = [s for s in stations if any(e.effective_status == "AVAILABLE" for e in s.evses)]
    return StationPage(items=stations, next_cursor=next_cursor)


@router.get("/summary", response_model=SummaryOut)
async def stations_summary(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    now: Now,
) -> SummaryOut:
    redis = request.app.state.redis
    cached = await SUMMARY_CACHE.get(redis, now)
    if cached is not None:
        summary, age = cached
        response.headers["Age"] = str(age)  # RFC 9111 §5.1
        return summary
    summary = await _compute_summary(session, now)
    await SUMMARY_CACHE.put(redis, summary, now)
    return summary


# One statement (ADR 0019). EVSEs come back grouped by (raw status, operator's last
# change), the two values the N1 rule reads, so effective_status is applied per group
# instead of per EVSE; a location counts as a station when it has a live EVSE.
_SUMMARY_SQL = text(
    """
    WITH loc AS (
        SELECT l.id, l.name, l.city, l.operator_id, b.display_name AS brand
        FROM locations l
        LEFT JOIN brands b ON b.id = l.brand_id
        WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
    ),
    evse AS (
        SELECT e.location_id, e.status, oh.last_change_at, e.id
        FROM evses e
        JOIN loc ON loc.id = e.location_id
        LEFT JOIN operator_heartbeats oh ON oh.operator_id = loc.operator_id
        WHERE e.removed_at IS NULL
    ),
    conn AS (
        SELECT c.standard, c.power_type, c.kw, evse.location_id
        FROM connectors c
        JOIN evse ON evse.id = c.evse_id
        WHERE c.removed_at IS NULL
    ),
    dc AS (
        SELECT location_id, max(kw) AS max_dc_kw
        FROM conn
        WHERE power_type = 'DC' AND kw IS NOT NULL
        GROUP BY location_id
    ),
    top AS (
        SELECT loc.id, loc.name, loc.brand, loc.city, dc.max_dc_kw
        FROM dc
        JOIN loc ON loc.id = dc.location_id
        ORDER BY dc.max_dc_kw DESC, loc.id
        LIMIT :most_powerful
    )
    SELECT eg.statuses, eg.changes, eg.evse_counts,
           bg.brands, bg.station_counts,
           sg.standards, sg.socket_counts,
           tg.top_ids, tg.top_names, tg.top_brands, tg.top_cities, tg.top_kws,
           dg.dc_50kw_plus, dg.dc_150kw_plus
    FROM (
        SELECT array_agg(status) AS statuses, array_agg(last_change_at) AS changes,
               array_agg(n) AS evse_counts
        FROM (SELECT status, last_change_at, count(*) AS n FROM evse GROUP BY 1, 2) g
    ) eg
    CROSS JOIN (
        SELECT array_agg(brand) AS brands, array_agg(n) AS station_counts
        FROM (
            SELECT loc.brand, count(*) AS n
            FROM loc
            WHERE EXISTS (SELECT 1 FROM evse WHERE evse.location_id = loc.id)
            GROUP BY loc.brand
        ) g
    ) bg
    CROSS JOIN (
        SELECT array_agg(standard) AS standards, array_agg(n) AS socket_counts
        FROM (SELECT standard, count(*) AS n FROM conn GROUP BY standard) g
    ) sg
    CROSS JOIN (
        SELECT array_agg(id ORDER BY max_dc_kw DESC, id) AS top_ids,
               array_agg(name ORDER BY max_dc_kw DESC, id) AS top_names,
               array_agg(brand ORDER BY max_dc_kw DESC, id) AS top_brands,
               array_agg(city ORDER BY max_dc_kw DESC, id) AS top_cities,
               array_agg(max_dc_kw ORDER BY max_dc_kw DESC, id) AS top_kws
        FROM top
    ) tg
    CROSS JOIN (
        SELECT count(*) FILTER (WHERE max_dc_kw >= :dc_50) AS dc_50kw_plus,
               count(*) FILTER (WHERE max_dc_kw >= :dc_150) AS dc_150kw_plus
        FROM dc
    ) dg
    """
)


async def _compute_summary(session: AsyncSession, now: datetime) -> SummaryOut:
    row = (
        await session.execute(
            _SUMMARY_SQL,
            {"most_powerful": MOST_POWERFUL_LIMIT, "dc_50": DC_50KW, "dc_150": DC_150KW},
        )
    ).one()

    # array_agg over no rows is NULL, not an empty array.
    evses_by_effective_status: dict[str, int] = {}
    for status, changed, n in zip(
        row.statuses or [], row.changes or [], row.evse_counts or [], strict=True
    ):
        es = effective_status(status, changed, now)
        evses_by_effective_status[es.status] = evses_by_effective_status.get(es.status, 0) + n

    stations_by_brand: dict[str, int] = {}
    for brand, n in zip(row.brands or [], row.station_counts or [], strict=True):
        label = brand or "χωρίς δίκτυο"
        stations_by_brand[label] = stations_by_brand.get(label, 0) + n

    sockets_by_label: dict[str, int] = {}
    for standard, n in zip(row.standards or [], row.socket_counts or [], strict=True):
        label = SOCKET_LABELS.get(standard, standard)
        sockets_by_label[label] = sockets_by_label.get(label, 0) + n

    most_powerful = zip(
        row.top_ids or [],
        row.top_names or [],
        row.top_brands or [],
        row.top_cities or [],
        row.top_kws or [],
        strict=True,
    )
    return SummaryOut(
        total_stations=sum(stations_by_brand.values()),
        total_evses=sum(evses_by_effective_status.values()),
        evses_by_effective_status=evses_by_effective_status,
        stations_by_brand=dict(sorted(stations_by_brand.items(), key=lambda kv: (-kv[1], kv[0]))),
        most_powerful=[
            PowerfulStationOut(
                id=station_id,
                name=name,
                brand=brand,
                max_dc_kw=kw,
                address=SummaryAddressOut(city=city),
            )
            for station_id, name, brand, city, kw in most_powerful
        ],
        dc_50kw_plus=row.dc_50kw_plus,
        dc_150kw_plus=row.dc_150kw_plus,
        sockets=[
            SocketCountOut(socket=label, count=n)
            for label, n in sorted(sockets_by_label.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
    )


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    parts = bbox.split(",")
    if len(parts) != 4:
        raise ProblemError(400, "invalid_bbox", "Invalid bbox", detail=f"got {bbox!r}")
    try:
        min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
    except ValueError as exc:
        raise ProblemError(400, "invalid_bbox", "Invalid bbox", detail=f"got {bbox!r}") from exc
    if min_lon >= max_lon or min_lat >= max_lat:
        raise ProblemError(400, "invalid_bbox", "Invalid bbox", detail=f"got {bbox!r}")
    return min_lon, min_lat, max_lon, max_lat


def _invalid_near(near: str) -> ProblemError:
    return ProblemError(
        400,
        "invalid_near",
        "Invalid near",
        detail=(
            f"near is lon,lat inside Greece (lon {MIN_LON:g} to {MAX_LON:g},"
            f" lat {MIN_LAT:g} to {MAX_LAT:g}); got {near!r}"
        ),
    )


def _parse_near(near: str) -> tuple[float, float]:
    parts = near.split(",")
    if len(parts) != 2:
        raise _invalid_near(near)
    try:
        lon, lat = (float(p) for p in parts)
    except ValueError as exc:
        raise _invalid_near(near) from exc
    # NaN fails every comparison and infinity the bounds, so neither gets through.
    if not (MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT):
        raise _invalid_near(near)
    return lon, lat


@router.get("/geo", response_model=GeoFeatureCollection)
async def list_stations_geo(
    session: Annotated[AsyncSession, Depends(get_session)],
    request: Request,
    response: Response,
    bbox: str | None = None,
) -> GeoFeatureCollection | Response:
    where_extra = ""
    params: dict[str, Any] = {}
    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = _parse_bbox(bbox)
        where_extra = _BBOX_CLAUSE
        params.update(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)

    rows = (
        await session.execute(
            text(
                f"""
                SELECT DISTINCT l.id, l.name, b.display_name AS brand,
                       ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon,
                       l.last_updated
                {_STATION_JOINS}
                {where_extra}
                ORDER BY l.id
                """
            ),
            params,
        )
    ).all()

    # The ETag is a fingerprint of exactly what the body contains (ids + last_updated),
    # not a separate "whole table changed" flag -- it still matches across requests
    # that return the same bbox slice, and still changes the moment any row in it does.
    etag = etag_of("|".join(f"{r.id}:{r.last_updated.isoformat()}" for r in rows))
    if none_match(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag

    return GeoFeatureCollection(
        features=[
            GeoFeature(
                geometry=GeoPoint(coordinates=(r.lon, r.lat)),
                properties=GeoProperties(id=r.id, name=r.name, brand=r.brand),
            )
            for r in rows
        ]
    )


@router.get("/{station_id}", response_model=StationOut)
async def get_station(
    station_id: str, session: Annotated[AsyncSession, Depends(get_session)], now: Now
) -> StationOut:
    rows = (
        await session.execute(
            text(
                f"""
                SELECT {_STATION_COLUMNS}
                {_STATION_JOINS}
                AND l.id = :station_id
                ORDER BY e.id, c.id
                """
            ),
            {"station_id": station_id},
        )
    ).all()
    if not rows:
        raise ProblemError(
            404, "not_found", "Station not found", instance=f"/v1/stations/{station_id}"
        )
    return _rows_to_stations(rows, now)[0]


# /tariffs and /history answer 404 for a station nobody may see, and 200 with an empty
# list for one without tariffs or events. Each is one statement: the station's row
# drives a LEFT JOIN, so a visible station always returns at least one row, all of its
# columns NULL when it has nothing to list, and an empty result means 404.
_VISIBLE_STATION = "l.id = :station_id AND l.publish AND NOT l.is_test AND l.removed_at IS NULL"


@router.get("/{station_id}/tariffs", response_model=StationTariffsOut)
async def get_station_tariffs(
    station_id: str, session: Annotated[AsyncSession, Depends(get_session)]
) -> StationTariffsOut:
    """The connectors' current tariffs (plan §2.4), reusing the M1 tariff model without
    pricing a session -- ``connector_tariffs`` carries every current tariff per
    connector (no "active" flag, decision N3), so a connector with more than one
    (the DEI Blue dual-tariff case) lists all of them in ``position`` order."""
    rows = (
        await session.execute(
            text(
                f"""
                SELECT c.id AS connector_id, ct.position, t.id AS tariff_id,
                       t.currency, t.type, t.elements
                FROM locations l
                LEFT JOIN (
                    evses e
                    JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
                    JOIN connector_tariffs ct ON ct.connector_id = c.id
                    JOIN tariffs t ON t.id = ct.tariff_id
                ) ON e.location_id = l.id AND e.removed_at IS NULL
                WHERE {_VISIBLE_STATION}
                ORDER BY c.id, ct.position
                """  # noqa: S608
            ),
            {"station_id": station_id},
        )
    ).all()
    if not rows:
        raise ProblemError(
            404, "not_found", "Station not found", instance=f"/v1/stations/{station_id}/tariffs"
        )
    return StationTariffsOut(
        station_id=station_id,
        tariffs=[
            ConnectorTariffOut(
                connector_id=r.connector_id,
                position=r.position,
                tariff_id=r.tariff_id,
                currency=r.currency,
                type=r.type,
                elements=r.elements,
            )
            for r in rows
            if r.connector_id is not None
        ],
    )


@router.get("/{station_id}/history", response_model=StationHistoryOut)
async def get_station_history(
    station_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    cursor: str | None = None,
) -> StationHistoryOut:
    """``status_events`` for every EVSE of this station, newest first (plan §2.4). Keyset
    pagination on ``(observed_at, evse_id)`` mirrors ADR 0012's cursor for ``/stations``,
    the same tie-break reason: many events share one ``observed_at`` (a sync run writes
    them all at once), so ``evse_id`` makes the cursor exact."""
    params: dict[str, Any] = {"station_id": station_id}
    where_extra = ""
    if cursor is not None:
        try:
            cursor_observed_at, cursor_evse_id = decode_history_cursor(cursor)
        except InvalidCursor as exc:
            raise ProblemError(400, "invalid_cursor", "Invalid cursor") from exc
        where_extra = " AND (se.observed_at, se.evse_id) < (:cursor_observed_at, :cursor_evse_id)"
        params["cursor_observed_at"] = cursor_observed_at
        params["cursor_evse_id"] = cursor_evse_id

    # where_extra only ever interpolates the fixed cursor clause above, never a value --
    # all values go through bind params, same as list_stations's identical pattern.
    rows = (
        await session.execute(
            text(
                f"""
                SELECT se.evse_id, se.observed_at, se.status, se.previous_status
                FROM locations l
                LEFT JOIN LATERAL (
                    SELECT se.evse_id, se.observed_at, se.status, se.previous_status
                    FROM status_events se
                    JOIN evses e ON e.id = se.evse_id
                    WHERE e.location_id = l.id
                    {where_extra}
                    ORDER BY se.observed_at DESC, se.evse_id DESC
                    LIMIT :fetch_limit
                ) se ON true
                WHERE {_VISIBLE_STATION}
                ORDER BY se.observed_at DESC, se.evse_id DESC
                """  # noqa: S608
            ),
            {**params, "fetch_limit": limit + 1},
        )
    ).all()
    if not rows:
        raise ProblemError(
            404, "not_found", "Station not found", instance=f"/v1/stations/{station_id}/history"
        )

    events = [r for r in rows if r.evse_id is not None]
    next_cursor = (
        encode_history_cursor(events[limit - 1].observed_at, events[limit - 1].evse_id)
        if len(events) > limit
        else None
    )
    return StationHistoryOut(
        station_id=station_id,
        events=[
            StatusEventOut(
                evse_id=r.evse_id,
                observed_at=r.observed_at,
                status=r.status,
                previous_status=r.previous_status,
            )
            for r in events[:limit]
        ],
        next_cursor=next_cursor,
    )
