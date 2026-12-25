"""Request/response shapes for ``POST /api/v1/cost/estimate`` (features.md §M1)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CostEstimateRequest(BaseModel):
    connector_id: int
    kwh: Decimal = Field(ge=0)
    minutes: int = Field(ge=0)
    start_at: datetime = Field(
        description=(
            "When charging starts. Time-of-day tariffs are read on the station's clock, "
            "its time zone in the registry, Europe/Athens when it names none or an "
            "unknown one: a time with an offset or Z is converted to that zone, a time "
            "without one is taken as the station's local time."
        )
    )
    parking_minutes: int = Field(default=0, ge=0)


class ComponentAmountOut(BaseModel):
    type: str
    amount: Decimal
    vat_rate: Decimal | None
    vat_declared: bool


class CostEstimateAlternative(BaseModel):
    tariff_id: int
    net: Decimal
    vat: Decimal
    total: Decimal
    breakdown: list[ComponentAmountOut]


class CostEstimateOut(BaseModel):
    """A single-tariff estimate. ``alternatives`` (N3) carries the other tariffs
    found on this connector when it has more than one current one (the DEI Blue
    dual-tariff case) -- this estimate's own fields keep using the first tariff by
    ``connector_tariffs.position`` for backward compatibility, and ``range_net``/
    ``range_total`` give the "from-to" span across this tariff plus ``alternatives``."""

    connector_id: int
    tariff_id: int
    net: Decimal
    vat: Decimal
    total: Decimal
    vat_declared: bool
    high_vat_energy_flag: bool
    breakdown: list[ComponentAmountOut]
    multiple_tariffs: bool = False
    range_net: tuple[Decimal, Decimal] | None = None
    range_total: tuple[Decimal, Decimal] | None = None
    alternatives: list[CostEstimateAlternative] = Field(default_factory=list)
