"""``GET /api/v1/meta``, ``/sync/status`` and ``/sources`` (plan §2.4).

``/sync/status`` reads the latest ``sync_runs`` row per feed (``static``/``dynamic``,
plan §2.3) -- the same table the worker writes on every collector run, nothing new.
``/sources`` is a hand-maintained list, not derived from the database: the licenses it
declares are a legal fact about data already ingested, not something a query can infer.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.meta.schemas import MetaOut, SourceOut, SourcesOut, SyncRunOut, SyncStatusOut
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1", tags=["meta"])

API_VERSION = "v1"

# brief/legal.md, brief/rag-corpus.md §99, brief/business.md:80 -- only data already
# ingested (ΜΥΦΑΗ via the worker's collector, OSM via the legacy osm_stations import,
# Open EV Data via the worker's vehicles_import, ADR 0022). Add a line here only once
# that source's ingest actually lands, per the project rule against claiming anything
# not backed by a running pipeline. Open EV Data's licence is MIT with an attribution
# requirement: the name and the repository's URL, in a visible place (its LICENSE).
SOURCES = (
    SourceOut(
        name="ΜΥΦΑΗ -- Μητρώο Υποδομών Φόρτισης Ηλεκτρικών Αυτοκινήτων",
        license="CC BY 4.0",
        url="https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/",
        attribution="Δεδομένα: ΜΥΦΑΗ, CC BY 4.0",
    ),
    SourceOut(
        name="OpenStreetMap",
        license="ODbL",
        url="https://www.openstreetmap.org/copyright",
        attribution="© OpenStreetMap contributors, ODbL",
    ),
    SourceOut(
        name="Open EV Data",
        license="MIT (with attribution requirement)",
        url="https://github.com/KilowattApp/open-ev-data",
        attribution="Open EV Data (https://github.com/KilowattApp/open-ev-data)",
    ),
)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


async def _sync_status(session: AsyncSession) -> SyncStatusOut:
    rows = (
        await session.execute(
            text(
                """
                SELECT DISTINCT ON (feed) feed, started_at, finished_at, outcome
                FROM sync_runs
                ORDER BY feed, started_at DESC
                """
            )
        )
    ).all()
    return SyncStatusOut(
        latest=[
            SyncRunOut(
                feed=r.feed, started_at=r.started_at, finished_at=r.finished_at, outcome=r.outcome
            )
            for r in rows
        ]
    )


@router.get("/sync/status", response_model=SyncStatusOut)
async def sync_status(session: Annotated[AsyncSession, Depends(get_session)]) -> SyncStatusOut:
    return await _sync_status(session)


@router.get("/sources", response_model=SourcesOut)
async def sources() -> SourcesOut:
    return SourcesOut(items=list(SOURCES))


@router.get("/meta", response_model=MetaOut)
async def meta(session: Annotated[AsyncSession, Depends(get_session)]) -> MetaOut:
    return MetaOut(
        api_version=API_VERSION,
        sync_status=await _sync_status(session),
        sources=SourcesOut(items=list(SOURCES)),
    )
