"""Response shapes for ``GET /api/v1/handover/points`` and ``/points/{id}`` (plan §2.4,
Φ4-T2, ADR 0025)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, RootModel


class HandoverPointOut(BaseModel):
    id: str = Field(description="The point's slug, e.g. ath-airport.")
    name: str = Field(description="Greek name.")
    name_en: str
    kind: Literal["airport", "port", "rail", "city"]
    lat: float
    lon: float
    source: str = Field(
        description="The OpenStreetMap element the coordinate is taken from"
        " (© OpenStreetMap contributors, ODbL)."
    )
    stations: int = Field(
        description="Charging stations within radius_km of the point: visible locations"
        " with a live EVSE."
    )
    dc_stations: int = Field(description="Of those, the ones with a live DC connector.")
    dc_50kw_plus: int = Field(
        description="Of those, the ones whose strongest DC connector is 50 kW or more. A"
        " connector whose power the registry does not give is not counted here."
    )


class HandoverPointList(RootModel[list[HandoverPointOut]]):
    """The cached form of the list; the endpoint answers with the bare array."""
