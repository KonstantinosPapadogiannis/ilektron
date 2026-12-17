"""``GET /api/v1/search`` (plan §2.4): stations only, by name/address/city.

``q``'s own ``%``/``_``/``\\`` are escaped before going into an ``ILIKE %...%``
pattern, so a caller's wildcards cannot turn a substring search into an unintended
match (the old backend's ``re.escape`` precaution, plan §1.3 "κρατάμε" list, applied
here to LIKE wildcards rather than regex metacharacters -- this query has no regex).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.search.schemas import SearchResultOut, SearchResults
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/search", tags=["search"])

DEFAULT_LIMIT = 25
MAX_LIMIT = 100


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@router.get("", response_model=SearchResults)
async def search(
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(min_length=1)],
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
) -> SearchResults:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    rows = (
        await session.execute(
            text(
                """
                SELECT l.id, l.name, l.address, l.city, b.display_name AS brand,
                       ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon
                FROM locations l
                LEFT JOIN brands b ON b.id = l.brand_id
                WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                    AND (l.name ILIKE :pattern ESCAPE '\\'
                         OR l.address ILIKE :pattern ESCAPE '\\'
                         OR l.city ILIKE :pattern ESCAPE '\\')
                ORDER BY l.id
                LIMIT :limit
                """
            ),
            {"pattern": pattern, "limit": limit},
        )
    ).all()
    return SearchResults(
        items=[
            SearchResultOut(
                id=r.id,
                name=r.name,
                address=r.address,
                city=r.city,
                brand=r.brand,
                lat=r.lat,
                lon=r.lon,
            )
            for r in rows
        ]
    )
