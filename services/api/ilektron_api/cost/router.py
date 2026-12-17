"""``POST /api/v1/cost/estimate`` (features.md §M1, plan §Φ2).

The tariff used is the connector's first current tariff (``connector_tariffs.position``
0 -- the registry's own order; DEI Blue's two tariffs on one connector do not merge, we
price against the one it lists first). A connector with no current tariff is
``404 tariff_not_found``: the API never guesses a price.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.cost.schemas import ComponentAmountOut, CostEstimateOut, CostEstimateRequest
from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionInput
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/cost", tags=["cost"])


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@router.post("/estimate", response_model=CostEstimateOut)
async def estimate(
    body: CostEstimateRequest, session: Annotated[AsyncSession, Depends(get_session)]
) -> CostEstimateOut:
    row = (
        await session.execute(
            text(
                """
                SELECT t.id, t.currency, t.type, t.elements
                FROM connector_tariffs ct
                JOIN tariffs t ON t.id = ct.tariff_id
                JOIN connectors c ON c.id = ct.connector_id
                WHERE ct.connector_id = :connector_id AND c.removed_at IS NULL
                ORDER BY ct.position
                LIMIT 1
                """
            ),
            {"connector_id": body.connector_id},
        )
    ).first()
    if row is None:
        raise ProblemError(
            404,
            "tariff_not_found",
            "No current tariff for this connector",
            instance="/v1/cost/estimate",
        )

    tariff = {"currency": row.currency, "type": row.type, "elements": row.elements}
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=body.kwh,
            minutes=body.minutes,
            start_at=body.start_at,
            parking_minutes=body.parking_minutes,
        ),
    )
    return CostEstimateOut(
        connector_id=body.connector_id,
        tariff_id=row.id,
        net=result.net,
        vat=result.vat,
        total=result.total,
        vat_declared=result.vat_declared,
        high_vat_energy_flag=result.high_vat_energy_flag,
        breakdown=[ComponentAmountOut(**c.model_dump()) for c in result.breakdown],
    )
