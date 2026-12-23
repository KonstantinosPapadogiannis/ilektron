"""Response shapes for ``GET /api/v1/vehicles`` and ``/vehicles/{id}`` (plan §2.4, ADR 0022,
ADR 0023)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field


class CurvePointOut(BaseModel):
    soc: float = Field(description="State of charge, 0-100 %.")
    kw: float


class VehicleOut(BaseModel):
    # The Open EV Data UUID, or the one given in config/vehicles_extra.yaml.
    id: uuid.UUID
    brand: str
    model: str
    variant: str | None
    release_year: int | None
    usable_kwh: float
    consumption_kwh_100km: float
    obc_kw: float | None = Field(
        description="On-board (AC) charger. Null when unknown, including a source value"
        " above 22 kW, which is the battery size copied into the field."
    )
    ac_phases: int | None
    ac_ports: list[str] = Field(description="Open EV Data's names: type1, type2.")
    dc_max_kw: float | None
    dc_ports: list[str] = Field(
        description="Open EV Data's names: ccs, chademo, tesla_ccs, tesla_suc."
    )
    dc_curve: list[CurvePointOut] | None = Field(
        description="Sorted by soc. Null when the source has no curve for the model."
    )
    dc_curve_is_default: bool = Field(
        description="True when the curve is an estimate: a generic shape, or one worked out"
        " from the maker's peak power and charge time."
    )
    source: Literal["open-ev-data", "extra"]
    source_url: str = Field(
        description="The pinned Open EV Data file, or the official brochure of an extra row."
    )


class VehicleList(BaseModel):
    # With ids: in the order they were asked, each once. With query: by brand and model.
    items: list[VehicleOut]
    # Asked ids that are not in the catalogue; always empty for a query.
    missing: list[uuid.UUID]
