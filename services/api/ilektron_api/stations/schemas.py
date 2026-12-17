"""Response shapes for ``/api/v1/stations*`` (ADR 0012).

``StationOut`` never carries ``owner_name``: the plan (§2.3) keeps it internal to the
brand rules, and the field simply does not exist on this model, so there is nothing to
forget to exclude.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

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
