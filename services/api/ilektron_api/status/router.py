"""``GET /api/v1/status?ids=`` (plan §2.4, ADR 0017): the live status of many stations in
one request, for the frontend's polling.

The frontend asks again every 60 s with ``If-None-Match`` (plan §2.1) and an unchanged
answer costs a 304. The body depends on the clock as well as the rows -- the N1 rule
masks an operator at 07:00, or once it passes two quiet hours by day, without any row
changing (ADR 0031) -- so the ETag is taken over the body itself, after
``effective_status``, not over the rows.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.etag import etag_of, none_match
from ilektron_api.stations.staleness import effective_status
from ilektron_api.status.schemas import EvseStatusOut, StationStatusOut, StatusOut
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/status", tags=["status"])

# The stations of one map view or one planner slip; 100 ids of the feed's longest (44
# characters) still fit in a 6 KB request line.
MAX_IDS = 100


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@router.get("", response_model=StatusOut)
async def live_status(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    now: Now,
    ids: Annotated[
        list[str],
        Query(
            min_length=1,
            max_length=MAX_IDS,
            description=(
                "Station ids, the parameter repeated once per station (`?ids=A&ids=B`)."
                " OCPI ids may contain a space or a comma, so they are never joined."
            ),
        ),
    ],
) -> StatusOut | Response:
    asked = list(dict.fromkeys(ids))
    rows = (
        await session.execute(
            text(
                """
                SELECT l.id, e.id AS evse_id, e.status, e.last_updated,
                       oh.last_change_at AS operator_last_change_at
                FROM locations l
                LEFT JOIN operator_heartbeats oh ON oh.operator_id = l.operator_id
                JOIN evses e ON e.location_id = l.id AND e.removed_at IS NULL
                WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                      AND l.id = ANY(:ids)
                ORDER BY l.id, e.id
                """
            ),
            {"ids": asked},
        )
    ).all()

    evses: dict[str, list[EvseStatusOut]] = {}
    for row in rows:
        es = effective_status(row.status, row.operator_last_change_at, now)
        evses.setdefault(row.id, []).append(
            EvseStatusOut(
                id=row.evse_id,
                effective_status=es.status,
                stale=es.stale,
                last_updated=row.last_updated,
            )
        )
    body = StatusOut(
        items=[StationStatusOut(id=i, evses=evses[i]) for i in asked if i in evses],
        missing=[i for i in asked if i not in evses],
    )

    # no-cache: a cache may keep the answer but must ask again before every reuse.
    headers = {"ETag": etag_of(body.model_dump_json()), "Cache-Control": "no-cache"}
    if none_match(request.headers.get("if-none-match"), headers["ETag"]):
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return body
