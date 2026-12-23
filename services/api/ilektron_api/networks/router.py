"""``GET /api/v1/networks`` and ``/networks/{slug}`` (plan §2.4).

Reads the ``brands`` table directly rather than ``config/brands.yaml``: the worker
(Φ1-T6, N6) is the only writer of that table, and it never inserts a row for a rule
marked ``unnamed: true`` -- there is no display name to list. Counting is per visible,
non-test, non-removed ``locations`` row, the same visibility rule every other public
stations endpoint uses (ADR 0012).

``/networks/{slug}`` is one query (ADR 0017): its aggregates come back as one row, the
EVSEs grouped by ``(status, operator last change)`` -- a handful of groups even for
DEI Blue's thousand stations -- so ``effective_status`` is applied per group in Python,
where the N1 rule lives, instead of once per EVSE.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.networks.schemas import NetworkDetailOut, NetworkList, NetworkOut
from ilektron_api.stations.router import SOCKET_LABELS
from ilektron_api.stations.schemas import SocketCountOut
from ilektron_api.stations.staleness import effective_status
from ilektron_common.problem import ProblemError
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


@router.get("/{slug}", response_model=NetworkDetailOut)
async def get_network(
    slug: str, session: Annotated[AsyncSession, Depends(get_session)], now: Now
) -> NetworkDetailOut:
    row = (
        await session.execute(
            text(
                """
                WITH net AS (
                    SELECT id, slug, display_name FROM brands WHERE slug = :slug
                ),
                loc AS (
                    SELECT l.id, l.operator_id
                    FROM locations l
                    JOIN net ON net.id = l.brand_id
                    WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
                ),
                evse AS (
                    SELECT e.id, e.location_id, e.status, oh.last_change_at
                    FROM evses e
                    JOIN loc ON loc.id = e.location_id
                    LEFT JOIN operator_heartbeats oh ON oh.operator_id = loc.operator_id
                    WHERE e.removed_at IS NULL
                ),
                conn AS (
                    SELECT c.standard, c.power_type, c.kw, evse.location_id,
                           EXISTS (
                               SELECT 1 FROM connector_tariffs ct WHERE ct.connector_id = c.id
                           ) AS priced
                    FROM connectors c
                    JOIN evse ON evse.id = c.evse_id
                    WHERE c.removed_at IS NULL
                )
                SELECT net.slug, net.display_name,
                       (SELECT count(*) FROM loc) AS station_count,
                       eg.statuses, eg.changes, eg.evse_counts,
                       sg.standards, sg.socket_counts,
                       ca.connector_count, ca.connectors_with_tariff,
                       ca.dc_station_count, ca.max_dc_kw
                FROM net
                CROSS JOIN (
                    SELECT array_agg(status) AS statuses, array_agg(last_change_at) AS changes,
                           array_agg(n) AS evse_counts
                    FROM (
                        SELECT status, last_change_at, count(*) AS n
                        FROM evse GROUP BY status, last_change_at
                    ) g
                ) eg
                CROSS JOIN (
                    SELECT array_agg(standard) AS standards, array_agg(n) AS socket_counts
                    FROM (SELECT standard, count(*) AS n FROM conn GROUP BY standard) g
                ) sg
                CROSS JOIN (
                    SELECT count(*) AS connector_count,
                           count(*) FILTER (WHERE priced) AS connectors_with_tariff,
                           count(DISTINCT location_id) FILTER (WHERE power_type = 'DC')
                               AS dc_station_count,
                           max(kw) FILTER (WHERE power_type = 'DC') AS max_dc_kw
                    FROM conn
                ) ca
                """
            ),
            {"slug": slug},
        )
    ).one_or_none()
    if row is None:
        raise ProblemError(404, "not_found", "Network not found", instance=f"/v1/networks/{slug}")

    # array_agg over no rows is NULL, not an empty array.
    by_status: dict[str, int] = {}
    for status, changed, n in zip(
        row.statuses or [], row.changes or [], row.evse_counts or [], strict=True
    ):
        es = effective_status(status, changed, now)
        by_status[es.status] = by_status.get(es.status, 0) + n

    sockets: dict[str, int] = {}
    for standard, n in zip(row.standards or [], row.socket_counts or [], strict=True):
        label = SOCKET_LABELS.get(standard, standard)
        sockets[label] = sockets.get(label, 0) + n

    return NetworkDetailOut(
        slug=row.slug,
        display_name=row.display_name,
        station_count=row.station_count,
        evse_count=sum(by_status.values()),
        evses_by_effective_status=by_status,
        dc_station_count=row.dc_station_count,
        max_dc_kw=row.max_dc_kw,
        sockets=[
            SocketCountOut(socket=label, count=n)
            for label, n in sorted(sockets.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        connector_count=row.connector_count,
        connectors_with_tariff=row.connectors_with_tariff,
    )
