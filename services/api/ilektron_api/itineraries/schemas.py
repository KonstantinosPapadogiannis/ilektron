# ruff: noqa: RUF001 -- the formula and Greek text, not Latin letters.
"""Shapes for ``POST /api/v1/itineraries/fit`` (M3, features.md §M3, ADR 0028).

Energies are exact decimals, as the brief's golden figures are; the floor, the margin,
the corridor and what a stop charges to are stated back with the answer, with the
corridor's source.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ilektron_api.bounds import MAX_LAT, MAX_LON, MIN_LAT, MIN_LON
from ilektron_api.ranking.schemas import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    ChargeOut,
    DriveOut,
    ExcludedOut,
    LocalizedText,
    LossesOut,
    OriginOut,
    PriceOut,
    RankConnectorOut,
    RankStationOut,
    RoadDataOut,
    SourceOut,
)
from ilektron_api.weather.schemas import WeatherOut

FitAssumption = Literal[
    "departure_now",  # the drive starts at the request's time
    "average_consumption",  # the vehicle's average kWh/100 km, whatever the road or weather
    "stop_charge_from_soc_min",  # a stop's charge is timed from the floor: an upper bound
    "leaves_when_charged",  # no parking time after the charge is priced
    "reliability_not_priced",  # no uptime term until M5 has an uptime history
    "dc_curve_estimated",  # the vehicle's DC curve is the source's default, not measured
]


class PlaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=MIN_LAT, le=MAX_LAT, description="WGS84.")
    lon: float = Field(ge=MIN_LON, le=MAX_LON, description="WGS84.")


class FitRequest(BaseModel):
    """A drive from ``origin`` to ``destination``: does the charge cover it, and if not,
    where to stop. A value left out is the one ``config/fit.yaml`` sets."""

    model_config = ConfigDict(extra="forbid")

    vehicle_id: UUID
    origin: PlaceIn
    destination: PlaceIn
    soc_from: int = Field(ge=1, le=100, description="State of charge at departure, % of usable.")
    soc_min: int | None = Field(
        None, ge=0, le=50, description="The floor to arrive with, % of usable."
    )
    margin_pct: int | None = Field(None, ge=0, le=100, description="Added to the energy, %.")
    corridor_km: int | None = Field(
        None, ge=1, le=20, description="Stops within this straight-line distance of the route."
    )
    stop_soc_to: int | None = Field(None, ge=1, le=100, description="What a stop charges to.")
    limit: int = Field(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Stops to return.")

    @model_validator(mode="after")
    def _distinct_places(self) -> FitRequest:
        if (self.origin.lat, self.origin.lon) == (self.destination.lat, self.destination.lon):
            raise ValueError("origin and destination must differ")
        return self


class FitVehicleOut(BaseModel):
    id: UUID
    brand: str
    model: str
    variant: str | None
    usable_kwh: float
    consumption_kwh_100km: float
    dc_curve_is_default: bool


class FerryOut(BaseModel):
    name: str = Field(
        description="The crossing's name in OpenStreetMap, e.g. «Πειραιάς - Ηράκλειο»."
    )
    port: OriginOut = Field(description="Where the crossing starts: the fit stops here.")
    km: Decimal


class RouteOut(BaseModel):
    km: Decimal = Field(description="The road driven: to the destination, or to the port.")
    minutes: int
    ends_at: Literal["destination", "port"]


class FitSettingsOut(BaseModel):
    soc_min: int
    margin_pct: int
    corridor_km: int
    corridor_source: SourceOut
    stop_soc_to: int


class StopOut(BaseModel):
    rank: int
    station: RankStationOut
    connector: RankConnectorOut
    from_start: DriveOut = Field(description="The road from the origin to the station.")
    detour: DriveOut = Field(
        description="Origin → station → end, less origin → end: what the stop adds. M2's"
        " drive term is this detour."
    )
    arrive_at: datetime
    wait_minutes: int | None
    charge: ChargeOut = Field(description="From soc_min to stop_soc_to: an upper bound.")
    opening: Literal["open", "unknown"]
    price: PriceOut | None
    money_eur: Decimal | None
    cost_eur: Decimal | None
    then_km: Decimal = Field(description="The road from the station to the end.")
    then_fits: bool = Field(
        description="Charged to stop_soc_to, the energy covers the rest with the margin."
    )


class FitOut(BaseModel):
    vehicle: FitVehicleOut
    origin: OriginOut
    destination: OriginOut
    departure_at: datetime
    route: RouteOut
    ferry: FerryOut | None = Field(
        description="The route goes on by sea: the fit ends at the port."
    )
    note: LocalizedText | None
    soc_from: int
    settings: FitSettingsOut
    needed_kwh: Decimal = Field(description="km × kWh/100 km / 100 × (1 + margin).")
    available_kwh: Decimal = Field(description="usable × (soc_from − soc_min) / 100.")
    fits: bool
    shortfall_kwh: Decimal
    reach_km: Decimal = Field(description="How far the energy above the floor drives.")
    arrival_soc: Decimal | None = Field(description="At the end, when it fits; rounded down.")
    stops: list[StopOut] | None = Field(description="Null when it fits.")
    stations_considered: int | None
    excluded: ExcludedOut | None
    assumptions: list[FitAssumption]
    losses: LossesOut
    road_data: RoadDataOut
    weather: WeatherOut | None = Field(
        description="At the first stop when the car gets there (M19 stage 1); null without"
        " stops. It changes no figure above."
    )
