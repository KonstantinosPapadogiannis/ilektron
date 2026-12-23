"""``GET /api/v1/stations`` and ``/stations/{id}`` (ADR 0012).

Every EVSE's ``effective_status`` is computed here, in one place, from its operator's
``operator_heartbeats`` row -- the N1 rule's only consumer on the read path. Nothing
downstream (the "available now" filter, the frontend, later MCP tools) is allowed to
read the raw ``status`` instead.

``GET /stations/geo`` (plan 2.4, pulled forward from its listed Φ3 slot into Φ1-T6) is
the map's one request: a compact GeoJSON FeatureCollection over the same ``locations``,
deliberately without the per-EVSE/connector payload ``/stations`` carries -- the map
draws pins, it does not need tariffs or live status to do that.
"""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.cache import ResponseCache
from ilektron_api.clock import Now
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
MOST_POWERFUL_LIMIT = 5
# DC power thresholds for the Drivers section's "fast charger" facts (plan Φ5).
DC_50KW = 50
DC_150KW = 150

# The home page's numbers are the same for every visitor, so they are computed at most
# once a minute (ADR 0015). They count effective_status as of when they were computed:
# after 07:00 or 23:00, or once an operator goes quiet, the summary can trail N1 by up
# to that minute. The station endpoints themselves are never cached.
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

_STATION_COLUMNS = """
    l.id, l.name, l.address, l.city, l.country,
    ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon,
    b.display_name AS brand, l.last_updated,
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
) -> StationPage:
    params: dict[str, Any] = {}
    where_extra = ""
    if cursor is not None:
        try:
            cursor_last_updated, cursor_id = decode_cursor(cursor)
        except InvalidCursor as exc:
            raise ProblemError(400, "invalid_cursor", "Invalid cursor") from exc
        where_extra = " AND (l.last_updated, l.id) < (:cursor_last_updated, :cursor_id)"
        params["cursor_last_updated"] = cursor_last_updated
        params["cursor_id"] = cursor_id

    # Fetch one extra page of location ids to know whether a next page exists, then
    # pull every EVSE/connector row only for the ids on this page.
    id_rows = (
        await session.execute(
            text(
                f"""
                SELECT DISTINCT l.id, l.last_updated
                {_STATION_JOINS}
                {where_extra}
                ORDER BY l.last_updated DESC, l.id DESC
                LIMIT :fetch_limit
                """
            ),
            {**params, "fetch_limit": limit + 1},
        )
    ).all()

    page_ids = [r.id for r in id_rows[:limit]]
    next_cursor = (
        encode_cursor(id_rows[limit - 1].last_updated, id_rows[limit - 1].id)
        if len(id_rows) > limit
        else None
    )

    if not page_ids:
        return StationPage(items=[], next_cursor=None)

    rows = (
        await session.execute(
            text(
                f"""
                SELECT {_STATION_COLUMNS}
                {_STATION_JOINS}
                AND l.id = ANY(:ids)
                ORDER BY l.last_updated DESC, l.id DESC, e.id, c.id
                """
            ),
            {"ids": page_ids},
        )
    ).all()
    stations = _rows_to_stations(rows, now)

    if status == "available":
        stations = [s for s in stations if any(e.effective_status == "AVAILABLE" for e in s.evses)]

    order = {sid: i for i, sid in enumerate(page_ids)}
    stations.sort(key=lambda s: order[s.id])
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


async def _compute_summary(session: AsyncSession, now: datetime) -> SummaryOut:
    rows = (
        await session.execute(
            text(
                f"""
                SELECT l.id AS location_id, b.display_name AS brand,
                       e.id AS evse_id, e.status AS evse_status,
                       oh.last_change_at AS operator_last_change_at
                {_STATION_JOINS}
                """
            )
        )
    ).all()

    stations_by_brand: dict[str, int] = {}
    evses_by_effective_status: dict[str, int] = {}
    seen_locations: set[str] = set()
    seen_evses: set[int] = set()
    for row in rows:
        if row.location_id not in seen_locations:
            seen_locations.add(row.location_id)
            brand = row.brand or "χωρίς δίκτυο"
            stations_by_brand[brand] = stations_by_brand.get(brand, 0) + 1
        if row.evse_id not in seen_evses:
            seen_evses.add(row.evse_id)
            es = effective_status(row.evse_status, row.operator_last_change_at, now)
            evses_by_effective_status[es.status] = evses_by_effective_status.get(es.status, 0) + 1

    powerful_rows = (
        await session.execute(
            text(
                """
                SELECT l.id, l.name, b.display_name AS brand, l.city,
                       MAX(c.kw) AS max_dc_kw
                FROM locations l
                LEFT JOIN brands b ON b.id = l.brand_id
                JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
                JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
                WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                      AND c.power_type = 'DC' AND c.kw IS NOT NULL
                GROUP BY l.id, l.name, b.display_name, l.city
                ORDER BY max_dc_kw DESC, l.id
                LIMIT :limit
                """
            ),
            {"limit": MOST_POWERFUL_LIMIT},
        )
    ).all()

    dc_threshold_rows = (
        await session.execute(
            text(
                """
                SELECT
                    count(DISTINCT l.id) FILTER (WHERE c.kw >= :dc_50) AS dc_50kw_plus,
                    count(DISTINCT l.id) FILTER (WHERE c.kw >= :dc_150) AS dc_150kw_plus
                FROM locations l
                JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
                JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
                WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                      AND c.power_type = 'DC' AND c.kw IS NOT NULL
                """
            ),
            {"dc_50": DC_50KW, "dc_150": DC_150KW},
        )
    ).one()

    socket_rows = (
        await session.execute(
            text(
                """
                SELECT c.standard, count(*) AS n
                FROM locations l
                JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
                JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
                WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                GROUP BY c.standard
                """
            )
        )
    ).all()
    sockets_by_label: dict[str, int] = {}
    for r in socket_rows:
        label = SOCKET_LABELS.get(r.standard, r.standard)
        sockets_by_label[label] = sockets_by_label.get(label, 0) + r.n

    return SummaryOut(
        total_stations=len(seen_locations),
        total_evses=len(seen_evses),
        evses_by_effective_status=evses_by_effective_status,
        stations_by_brand=stations_by_brand,
        most_powerful=[
            PowerfulStationOut(
                id=r.id,
                name=r.name,
                brand=r.brand,
                max_dc_kw=r.max_dc_kw,
                address=SummaryAddressOut(city=r.city),
            )
            for r in powerful_rows
        ],
        dc_50kw_plus=dc_threshold_rows.dc_50kw_plus,
        dc_150kw_plus=dc_threshold_rows.dc_150kw_plus,
        sockets=[SocketCountOut(socket=label, count=n) for label, n in sockets_by_label.items()],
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


@router.get("/geo", response_model=GeoFeatureCollection)
async def list_stations_geo(
    session: Annotated[AsyncSession, Depends(get_session)],
    request: Request,
    response: Response,
    bbox: str | None = None,
) -> GeoFeatureCollection:
    where_extra = ""
    params: dict[str, Any] = {}
    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = _parse_bbox(bbox)
        where_extra = " AND l.geom && ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)"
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
    fingerprint = "|".join(f"{r.id}:{r.last_updated.isoformat()}" for r in rows)
    etag = f'"{hashlib.sha256(fingerprint.encode()).hexdigest()}"'
    if request.headers.get("if-none-match") == etag:
        response.status_code = 304
        response.headers["ETag"] = etag
        return GeoFeatureCollection(features=[])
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


async def _station_exists(session: AsyncSession, station_id: str) -> bool:
    row = (
        await session.execute(
            text(
                "SELECT 1 FROM locations WHERE id = :station_id"
                " AND publish AND NOT is_test AND removed_at IS NULL"
            ),
            {"station_id": station_id},
        )
    ).first()
    return row is not None


@router.get("/{station_id}/tariffs", response_model=StationTariffsOut)
async def get_station_tariffs(
    station_id: str, session: Annotated[AsyncSession, Depends(get_session)]
) -> StationTariffsOut:
    """The connectors' current tariffs (plan §2.4), reusing the M1 tariff model without
    pricing a session -- ``connector_tariffs`` carries every current tariff per
    connector (no "active" flag, decision N3), so a connector with more than one
    (the DEI Blue dual-tariff case) lists all of them in ``position`` order."""
    if not await _station_exists(session, station_id):
        raise ProblemError(
            404, "not_found", "Station not found", instance=f"/v1/stations/{station_id}/tariffs"
        )
    rows = (
        await session.execute(
            text(
                """
                SELECT c.id AS connector_id, ct.position, t.id AS tariff_id,
                       t.currency, t.type, t.elements
                FROM locations l
                JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
                JOIN connectors c ON c.evse_id = e.id AND c.removed_at IS NULL
                JOIN connector_tariffs ct ON ct.connector_id = c.id
                JOIN tariffs t ON t.id = ct.tariff_id
                WHERE l.id = :station_id
                ORDER BY c.id, ct.position
                """
            ),
            {"station_id": station_id},
        )
    ).all()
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
    if not await _station_exists(session, station_id):
        raise ProblemError(
            404, "not_found", "Station not found", instance=f"/v1/stations/{station_id}/history"
        )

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
                FROM status_events se
                JOIN evses e ON e.id = se.evse_id
                WHERE e.location_id = :station_id
                {where_extra}
                ORDER BY se.observed_at DESC, se.evse_id DESC
                LIMIT :fetch_limit
                """  # noqa: S608
            ),
            {**params, "fetch_limit": limit + 1},
        )
    ).all()

    next_cursor = (
        encode_history_cursor(rows[limit - 1].observed_at, rows[limit - 1].evse_id)
        if len(rows) > limit
        else None
    )
    page = rows[:limit]
    return StationHistoryOut(
        station_id=station_id,
        events=[
            StatusEventOut(
                evse_id=r.evse_id,
                observed_at=r.observed_at,
                status=r.status,
                previous_status=r.previous_status,
            )
            for r in page
        ],
        next_cursor=next_cursor,
    )
