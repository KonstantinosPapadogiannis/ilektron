"""Response shapes for ``/api/v1/stations*`` (ADR 0012).

``StationOut`` never carries ``owner_name``: the plan (§2.3) keeps it internal to the
brand rules, and the field simply does not exist on this model, so there is nothing to
forget to exclude.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from ilektron_api.doubts import DOUBT_DESCRIPTION, Doubt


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
    doubt: Doubt | None = Field(description=DOUBT_DESCRIPTION)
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


class SummaryAddressOut(BaseModel):
    city: str | None


class PowerfulStationOut(BaseModel):
    id: str
    name: str | None
    brand: str | None
    max_dc_kw: Decimal
    address: SummaryAddressOut


class SocketCountOut(BaseModel):
    socket: str
    count: int


class SummaryOut(BaseModel):
    total_stations: int
    total_evses: int
    evses_by_effective_status: dict[str, int]
    stations_by_brand: dict[str, int]
    most_powerful: list[PowerfulStationOut]
    # Stations with at least one DC connector at or above the threshold (plan Φ5, Drivers section).
    dc_150kw_plus: int
    dc_50kw_plus: int
    # Connector count per OCPI standard, shortened to the frontend's SocketCode literal
    # (e.g. "IEC_62196_T2_COMBO" -> "T2_COMBO") via router.SOCKET_LABELS -- a renaming of a
    # closed OCPI 2.2 enum, not invented data; `ConnectorOut.standard` itself stays raw.
    sockets: list[SocketCountOut]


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
