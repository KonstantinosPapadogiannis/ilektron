"""Response shapes for ``/api/v1/stations*`` (ADR 0012).

``StationOut`` never carries ``owner_name``: the plan (§2.3) keeps it internal to the
brand rules, and the field simply does not exist on this model, so there is nothing to
forget to exclude.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class ConnectorOut(BaseModel):
    id: int
    standard: str
    power_type: str
    kw: Decimal | None


class EvseOut(BaseModel):
    id: int
    status: str
    effective_status: str
    stale: bool
    last_updated: datetime
    connectors: list[ConnectorOut]


class StationOut(BaseModel):
    id: str
    name: str | None
    address: str
    city: str
    country: str
    lat: Decimal
    lon: Decimal
    brand: str | None
    operator_name: str | None
    evses: list[EvseOut]


class StationPage(BaseModel):
    items: list[StationOut]
    next_cursor: str | None


class GeoProperties(BaseModel):
    id: str
    name: str | None
    brand: str | None


class GeoPoint(BaseModel):
    type: str = "Point"
    coordinates: tuple[Decimal, Decimal]


class GeoFeature(BaseModel):
    type: str = "Feature"
    geometry: GeoPoint
    properties: GeoProperties


class GeoFeatureCollection(BaseModel):
    type: str = "FeatureCollection"
    features: list[GeoFeature]


class SummaryOut(BaseModel):
    total_stations: int
    total_evses: int
    evses_by_effective_status: dict[str, int]
    stations_by_brand: dict[str, int]


class ConnectorTariffOut(BaseModel):
    """``elements`` is the OCPI tariff structure as stored (``tariffs.elements``,
    a list of ``{price_components, restrictions}``) -- the same shape the M1 engine
    reads via ``TariffElementRule.from_raw``, passed through rather than reshaped, so
    this endpoint and the pricing engine can never drift apart on what a tariff means."""

    connector_id: int
    position: int
    tariff_id: int
    currency: str
    type: str
    elements: list[dict[str, Any]]


class StationTariffsOut(BaseModel):
    station_id: str
    tariffs: list[ConnectorTariffOut]


class StatusEventOut(BaseModel):
    evse_id: int
    observed_at: datetime
    status: str
    previous_status: str | None


class StationHistoryOut(BaseModel):
    station_id: str
    events: list[StatusEventOut]
    next_cursor: str | None
