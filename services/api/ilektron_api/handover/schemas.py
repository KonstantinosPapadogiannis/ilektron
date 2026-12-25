"""Shapes for ``GET /api/v1/handover/points`` and ``/points/{id}`` (plan §2.4, Φ4-T2,
ADR 0025), and for ``POST /api/v1/handover/plan``, the rank from a point (Φ4-T4)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from ilektron_api.bounds import MAX_LAT, MAX_LON, MIN_LAT, MIN_LON
from ilektron_api.ranking.schemas import (
    DEFAULT_LIMIT,
    DEFAULT_RADIUS_KM,
    MAX_LIMIT,
    MAX_RADIUS_KM,
    OriginOut,
    RankOut,
)
from ilektron_api.weather.schemas import WeatherOut

POINT_ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"
POINT_ID_MAX = 64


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
        " with a live EVSE, leaving out those whose point was found by hand not to be"
        " where the station is (ADR 0033)."
    )
    dc_stations: int = Field(description="Of those, the ones with a live DC connector.")
    dc_50kw_plus: int = Field(
        description="Of those, the ones whose strongest DC connector is 50 kW or more. A"
        " connector whose power the registry does not give is not counted here."
    )


class HandoverPointList(RootModel[list[HandoverPointOut]]):
    """The cached form of the list; the endpoint answers with the bare array."""


class PlanRequest(BaseModel):
    """A plan from a handover point, or from coordinates (the driver's own position): one
    of the two. It weighs time as ``config/ranking.yaml`` does and offers public chargers
    only; ``POST /v1/stations/rank`` takes other weights, sockets and access."""

    model_config = ConfigDict(extra="forbid")

    vehicle_id: UUID
    point: str | None = Field(
        None,
        pattern=POINT_ID,
        max_length=POINT_ID_MAX,
        description="A handover point's id, e.g. ath-airport.",
    )
    lat: float | None = Field(
        None, ge=MIN_LAT, le=MAX_LAT, description="The origin without a point, WGS84."
    )
    lon: float | None = Field(
        None, ge=MIN_LON, le=MAX_LON, description="The origin without a point, WGS84."
    )
    soc_from: int = Field(ge=0, le=99, description="State of charge at plug-in, % of usable.")
    soc_to: int = Field(ge=1, le=100, description="State of charge to charge to.")
    radius_km: int = Field(
        DEFAULT_RADIUS_KM, ge=1, le=MAX_RADIUS_KM, description="Stations within this distance."
    )
    limit: int = Field(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Options to return.")

    @model_validator(mode="after")
    def _one_origin_and_upwards(self) -> PlanRequest:
        coordinates = (self.lat is not None, self.lon is not None)
        if self.point is not None and any(coordinates):
            raise ValueError("a point or coordinates, not both")
        if self.point is None and not all(coordinates):
            raise ValueError("a point, or both lat and lon")
        if self.soc_to <= self.soc_from:
            raise ValueError("soc_to must be above soc_from")
        return self


class PlanOriginOut(OriginOut):
    point: str | None = Field(description="The handover point's id; null for coordinates.")


class HandoverPlanOut(RankOut):
    """The rank from the point: its options and why, on which assumptions, and how far
    the charge takes the car."""

    origin: PlanOriginOut
    range_added_km: int = Field(
        description="The stored energy at the vehicle's average consumption, rounded down."
    )
    weather: WeatherOut = Field(
        description="At the first option's station when the car gets there, or at the"
        " origin now when there is none (M19 stage 1). It changes no figure above."
    )
