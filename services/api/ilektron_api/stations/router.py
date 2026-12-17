"""``GET /api/v1/stations`` and ``/stations/{id}`` (ADR 0012).

Every EVSE's ``effective_status`` is computed here, in one place, from its operator's
``operator_heartbeats`` row -- the N1 rule's only consumer on the read path. Nothing
downstream (the "available now" filter, the frontend, later MCP tools) is allowed to
read the raw ``status`` instead.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.stations.cursor import InvalidCursor, decode_cursor, encode_cursor
from ilektron_api.stations.schemas import ConnectorOut, EvseOut, StationOut, StationPage
from ilektron_api.stations.staleness import effective_status
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/stations", tags=["stations"])

DEFAULT_LIMIT = 25
MAX_LIMIT = 100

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
    status: Literal["available"] | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    cursor: str | None = None,
) -> StationPage:
    now = datetime.now(UTC)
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


@router.get("/{station_id}", response_model=StationOut)
async def get_station(
    station_id: str, session: Annotated[AsyncSession, Depends(get_session)]
) -> StationOut:
    now = datetime.now(UTC)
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
