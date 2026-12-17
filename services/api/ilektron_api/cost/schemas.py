"""Request/response shapes for ``POST /api/v1/cost/estimate`` (features.md §M1)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CostEstimateRequest(BaseModel):
    connector_id: int
    kwh: Decimal = Field(ge=0)
    minutes: int = Field(ge=0)
    start_at: datetime
    parking_minutes: int = Field(default=0, ge=0)


class ComponentAmountOut(BaseModel):
    type: str
    amount: Decimal
    vat_rate: Decimal | None
    vat_declared: bool


class CostEstimateOut(BaseModel):
    connector_id: int
    tariff_id: int
    net: Decimal
    vat: Decimal
    total: Decimal
    vat_declared: bool
    high_vat_energy_flag: bool
    breakdown: list[ComponentAmountOut]
