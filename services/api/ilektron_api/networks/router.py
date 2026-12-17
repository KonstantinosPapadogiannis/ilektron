"""``GET /api/v1/networks`` (plan §2.4).

Reads the ``brands`` table directly rather than ``config/brands.yaml``: the worker
(Φ1-T6, N6) is the only writer of that table, and it never inserts a row for a rule
marked ``unnamed: true`` -- there is no display name to list. Counting is per visible,
non-test, non-removed ``locations`` row, the same visibility rule every other public
stations endpoint uses (ADR 0012).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.networks.schemas import NetworkList, NetworkOut
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/networks", tags=["networks"])


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@router.get("", response_model=NetworkList)
async def list_networks(session: Annotated[AsyncSession, Depends(get_session)]) -> NetworkList:
    rows = (
        await session.execute(
            text(
                """
                SELECT b.slug, b.display_name, count(l.id) AS station_count
                FROM brands b
                LEFT JOIN locations l
                    ON l.brand_id = b.id AND l.publish AND NOT l.is_test AND l.removed_at IS NULL
                GROUP BY b.id, b.slug, b.display_name
                ORDER BY b.display_name
                """
            )
        )
    ).all()
    return NetworkList(
        items=[
            NetworkOut(slug=r.slug, display_name=r.display_name, station_count=r.station_count)
            for r in rows
        ]
    )
