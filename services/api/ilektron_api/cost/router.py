"""``POST /api/v1/cost/estimate`` (features.md §M1, plan §Φ2, decision N3).

A connector can carry more than one current tariff (``connector_tariffs`` has no
"active" flag; every row is current) -- the clearest case is DEI Blue, whose registry
entry does not distinguish which of its two tariffs on a connector actually applies.
Per N3 the engine prices *all* of them and the response carries a "from-to" range
(``range_net``/``range_total``) plus each tariff's own estimate in ``alternatives``,
instead of silently picking one. The top-level fields still describe the first tariff
by ``connector_tariffs.position``, so a client reading only ``net``/``total`` keeps
working. A connector with no current tariff is ``404 tariff_not_found``: the API never
guesses a price.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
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


@router.post("/estimate", response_model=CostEstimateOut)
async def estimate(
    body: CostEstimateRequest, session: Annotated[AsyncSession, Depends(get_session)]
) -> CostEstimateOut:
    rows = (
        await session.execute(
            text(
                """
                SELECT t.id, t.currency, t.type, t.elements, t.raw
                FROM connector_tariffs ct
                JOIN tariffs t ON t.id = ct.tariff_id
                JOIN connectors c ON c.id = ct.connector_id
                WHERE ct.connector_id = :connector_id AND c.removed_at IS NULL
                ORDER BY ct.position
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
        start_at=body.start_at,
        parking_minutes=body.parking_minutes,
    )
    estimates = [(row, _estimate(row, session_input)) for row in rows]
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
