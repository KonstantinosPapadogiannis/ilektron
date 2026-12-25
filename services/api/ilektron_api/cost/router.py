"""``POST /api/v1/cost/estimate`` (features.md §M1, plan §Φ2, decision N3).

A connector can carry more than one current tariff (``connector_tariffs`` has no
"active" flag; every row is current) -- the clearest case is DEI Blue, whose registry
entry does not distinguish which of its two tariffs on a connector actually applies.
Per N3 the engine prices *all* of them and the response carries a "from-to" range
(``range_net``/``range_total``) plus each tariff's own estimate in ``alternatives``,
instead of silently picking one. The top-level fields are the dearest tariff for this
session, the lower tariff id on a tie, and ``alternatives`` run from the cheapest: the
feed's order says nothing and changes between syncs, so a client reading only
``net``/``total`` gets the price the ranking ranks by, which never understates the cost
(ADR 0032). A connector with no current tariff is ``404 tariff_not_found``: the API never
guesses a price.

A tariff's time-of-day restrictions (``start_time``/``end_time``) are on the station's
clock (OCPI), so ``start_at`` is moved to the station's zone, ``locations.time_zone``,
before the engine reads its time of day: a time with an offset is converted, one
without is taken as the station's wall-clock time. A station that names no zone, or
one we do not know, is read in Europe/Athens (ADR 0013).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.cost.schemas import (
    ComponentAmountOut,
    CostEstimateAlternative,
    CostEstimateOut,
    CostEstimateRequest,
)
from ilektron_api.domain.ranking.hours import zone_of
from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionEstimate, SessionInput
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/cost", tags=["cost"])


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


def _estimate(row: Any, session_input: SessionInput) -> SessionEstimate:
    tariff = {"currency": row.currency, "type": row.type, "elements": row.elements}
    raw = row.raw or {}
    if "min_price" in raw:
        tariff["min_price"] = raw["min_price"]
    if "max_price" in raw:
        tariff["max_price"] = raw["max_price"]
    return estimate_session_cost(tariff, session_input)


def _dearest_first(
    estimates: list[tuple[Any, SessionEstimate]],
) -> list[tuple[Any, SessionEstimate]]:
    """The dearest total first, the lower tariff id on a tie; then the others from the
    cheapest, the lower id first on a tie."""
    dearest = max(estimates, key=lambda pair: (pair[1].total, -pair[0].id))
    others = sorted(
        (pair for pair in estimates if pair is not dearest),
        key=lambda pair: (pair[1].total, pair[0].id),
    )
    return [dearest, *others]


def _on_station_clock(start_at: datetime, time_zone: str | None) -> datetime:
    zone = zone_of(time_zone)
    if start_at.tzinfo is None:
        return start_at.replace(tzinfo=zone)
    return start_at.astimezone(zone)


@router.post("/estimate", response_model=CostEstimateOut)
async def estimate(
    body: CostEstimateRequest, session: Annotated[AsyncSession, Depends(get_session)]
) -> CostEstimateOut:
    rows = (
        await session.execute(
            text(
                """
                SELECT t.id, t.currency, t.type, t.elements, t.raw, l.time_zone
                FROM connector_tariffs ct
                JOIN tariffs t ON t.id = ct.tariff_id
                JOIN connectors c ON c.id = ct.connector_id
                JOIN evses e ON e.id = c.evse_id
                JOIN locations l ON l.id = e.location_id
                WHERE ct.connector_id = :connector_id AND c.removed_at IS NULL
                ORDER BY t.id
                """
            ),
            {"connector_id": body.connector_id},
        )
    ).all()
    if not rows:
        raise ProblemError(
            404,
            "tariff_not_found",
            "No current tariff for this connector",
            instance="/v1/cost/estimate",
        )

    session_input = SessionInput(
        kwh=body.kwh,
        minutes=body.minutes,
        start_at=_on_station_clock(body.start_at, rows[0].time_zone),
        parking_minutes=body.parking_minutes,
    )
    estimates = _dearest_first([(row, _estimate(row, session_input)) for row in rows])
    primary_row, primary = estimates[0]

    out = CostEstimateOut(
        connector_id=body.connector_id,
        tariff_id=primary_row.id,
        net=primary.net,
        vat=primary.vat,
        total=primary.total,
        vat_declared=primary.vat_declared,
        high_vat_energy_flag=primary.high_vat_energy_flag,
        breakdown=[ComponentAmountOut(**c.model_dump()) for c in primary.breakdown],
    )
    if len(estimates) > 1:
        nets = [e.net for _, e in estimates]
        totals = [e.total for _, e in estimates]
        out.multiple_tariffs = True
        out.range_net = (min(nets), max(nets))
        out.range_total = (min(totals), max(totals))
        out.alternatives = [
            CostEstimateAlternative(
                tariff_id=row.id,
                net=e.net,
                vat=e.vat,
                total=e.total,
                breakdown=[ComponentAmountOut(**c.model_dump()) for c in e.breakdown],
            )
            for row, e in estimates[1:]
        ]
    return out
