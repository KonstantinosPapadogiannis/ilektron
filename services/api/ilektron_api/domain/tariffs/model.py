"""Inputs and outputs of the M1 tariff engine (plan §Φ2, features.md §M1)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class SessionInput(BaseModel):
    kwh: Decimal = Field(ge=0)
    minutes: int = Field(ge=0)
    start_at: datetime
    power_kw: Decimal | None = Field(default=None, ge=0)
    parking_minutes: int = Field(default=0, ge=0)


class ComponentAmount(BaseModel):
    type: str
    amount: Decimal
    vat_rate: Decimal | None
    vat_declared: bool


class SessionEstimate(BaseModel):
    net: Decimal
    vat: Decimal
    total: Decimal
    vat_declared: bool
    high_vat_energy_flag: bool
    breakdown: list[ComponentAmount]
    price_capped: bool = False
