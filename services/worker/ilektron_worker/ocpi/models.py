"""OCPI 2.2 Locations as the MYFAH registry publishes them.

Two shapes come out of the registry:

- the static file: full Locations (address, coordinates, operator, EVSEs, connectors);
- the dynamic file: the same ids with EVSE status and, per connector, the tariffs in the
  non-standard ``_openapiTariffs`` field. It has no ``publish``, operator or coordinates.

The models are tolerant readers: unknown fields are ignored, but the fields we rely on
are typed and checked. Quirks of the source handled here:

- timestamps carry no zone and 0 to 3 decimals; they are UTC (plan §1.1), so a naive
  value is read as UTC and an explicit offset is converted;
- coordinates, prices and VAT are strings; money and rates become ``Decimal``;
- VAT is ``"6"``, ``"6.0"``, ``"24"``, ``"4"`` or missing; ``"6.0"`` reads as 6 and a
  missing value stays ``None`` (shown as "VAT not declared", never assumed);
- ``step_size`` is missing on some components and 0 on some FLAT ones; both are kept
  as they are for the data quality rules and the tariff engine to judge;
- tariff type ``DEFAULT`` is outside OCPI and is kept as text.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PrivateAttr,
    model_validator,
)


def _utc(value: Any) -> Any:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    return value


UtcDateTime = Annotated[datetime, BeforeValidator(_utc)]


def _decimal(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"not a number: {value!r}") from exc
    return value


def _vat(value: Any) -> Any:
    """``"6.0"`` and ``"6"`` are the same rate; keep integral rates without a scale."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    rate = _decimal(value)
    if isinstance(rate, Decimal) and rate == rate.to_integral_value():
        return rate.quantize(Decimal(1))
    return rate


Money = Annotated[Decimal, BeforeValidator(_decimal), Field(ge=0)]
VatRate = Annotated[Decimal | None, BeforeValidator(_vat), Field(ge=0, le=100)]
Latitude = Annotated[Decimal, BeforeValidator(_decimal), Field(ge=-90, le=90)]
Longitude = Annotated[Decimal, BeforeValidator(_decimal), Field(ge=-180, le=180)]


class EvseStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    BLOCKED = "BLOCKED"
    CHARGING = "CHARGING"
    INOPERATIVE = "INOPERATIVE"
    OUTOFORDER = "OUTOFORDER"
    PLANNED = "PLANNED"
    REMOVED = "REMOVED"
    RESERVED = "RESERVED"
    UNKNOWN = "UNKNOWN"


class PowerType(StrEnum):
    AC_1_PHASE = "AC_1_PHASE"
    AC_2_PHASE = "AC_2_PHASE"
    AC_2_PHASE_SPLIT = "AC_2_PHASE_SPLIT"
    AC_3_PHASE = "AC_3_PHASE"
    DC = "DC"


class ConnectorFormat(StrEnum):
    SOCKET = "SOCKET"
    CABLE = "CABLE"


class PriceComponentType(StrEnum):
    ENERGY = "ENERGY"
    FLAT = "FLAT"
    PARKING_TIME = "PARKING_TIME"
    TIME = "TIME"


# OCPI 2.2.1 TariffType; anything else (the registry's DEFAULT) is kept but flagged.
STANDARD_TARIFF_TYPES = frozenset(
    {"AD_HOC_PAYMENT", "PROFILE_CHEAP", "PROFILE_FAST", "PROFILE_GREEN", "REGULAR"}
)


class OcpiModel(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)


class GeoLocation(OcpiModel):
    latitude: Latitude
    longitude: Longitude


class DisplayText(OcpiModel):
    language: str
    text: str


class Image(OcpiModel):
    url: str
    category: str | None = None
    type: str | None = None
    width: int | None = None
    height: int | None = None


class BusinessDetails(OcpiModel):
    name: str | None = None
    website: str | None = None
    logo: Image | None = None


class RegularHours(OcpiModel):
    weekday: int = Field(ge=1, le=7)
    period_begin: str = Field(pattern=r"^\d{2}:\d{2}$")
    period_end: str = Field(pattern=r"^\d{2}:\d{2}$")


class ExceptionalPeriod(OcpiModel):
    period_begin: UtcDateTime
    period_end: UtcDateTime


class Hours(OcpiModel):
    twentyfourseven: bool
    regular_hours: list[RegularHours] = Field(default_factory=list)
    exceptional_openings: list[ExceptionalPeriod] = Field(default_factory=list)
    exceptional_closings: list[ExceptionalPeriod] = Field(default_factory=list)


class PriceComponent(OcpiModel):
    type: PriceComponentType
    price: Money
    vat: VatRate = None
    step_size: int | None = Field(default=None, ge=0)

    @property
    def vat_declared(self) -> bool:
        return self.vat is not None


class TariffElement(OcpiModel):
    price_components: list[PriceComponent] = Field(min_length=1)
    # Absent in the registry today; kept raw for the tariff engine (Φ2).
    restrictions: dict[str, Any] | None = None


class Tariff(OcpiModel):
    """A connector tariff from ``_openapiTariffs``.

    The registry gives tariffs no id and no ``last_updated``, so a tariff is identified
    by ``content_hash``: the SHA-256 of its normalised content. ``"6"`` and ``"6.0"``
    therefore hash the same, and any change of price, step or VAT gives a new hash.
    """

    currency: str = Field(min_length=3, max_length=3)
    type: str
    elements: list[TariffElement] = Field(min_length=1)
    _raw: dict[str, Any] = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _keep_raw(cls, data: Any, handler: Any) -> Tariff:
        tariff: Tariff = handler(data)
        if isinstance(data, dict):
            tariff._raw = data
        return tariff

    @property
    def raw(self) -> dict[str, Any]:
        """The tariff exactly as the source sent it."""
        return self._raw

    @property
    def is_standard_type(self) -> bool:
        return self.type in STANDARD_TARIFF_TYPES

    @property
    def content_hash(self) -> str:
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()


class StaticConnector(OcpiModel):
    id: str = Field(min_length=1)
    standard: str
    format: ConnectorFormat
    power_type: PowerType
    max_voltage: int = Field(ge=0)
    max_amperage: int = Field(ge=0)
    max_electric_power: int | None = Field(default=None, ge=0)
    terms_and_conditions: str | None = None
    last_updated: UtcDateTime


def _unique(values: list[str], what: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"{what} {value!r} repeats")
        seen.add(value)


class StaticEvse(OcpiModel):
    uid: str = Field(min_length=1)
    evse_id: str | None = None
    status: EvseStatus
    capabilities: list[str] = Field(default_factory=list)
    coordinates: GeoLocation | None = None
    floor_level: str | None = None
    physical_reference: str | None = None
    parking_restrictions: list[str] = Field(default_factory=list)
    connectors: list[StaticConnector] = Field(min_length=1)
    last_updated: UtcDateTime

    @model_validator(mode="after")
    def _connector_ids_unique(self) -> StaticEvse:
        _unique([c.id for c in self.connectors], "connector id")
        return self


class StaticLocation(OcpiModel):
    country_code: str
    party_id: str
    id: str = Field(min_length=1)
    publish: bool
    name: str | None = None
    address: str
    city: str
    postal_code: str | None = None
    country: str
    coordinates: GeoLocation
    parking_type: str | None = None
    evses: list[StaticEvse] = Field(default_factory=list)
    directions: list[DisplayText] = Field(default_factory=list)
    operator: BusinessDetails | None = None
    suboperator: BusinessDetails | None = None
    owner: BusinessDetails | None = None
    facilities: list[str] = Field(default_factory=list)
    time_zone: str | None = None
    opening_times: Hours | None = None
    last_updated: UtcDateTime

    @model_validator(mode="after")
    def _evse_uids_unique(self) -> StaticLocation:
        # A uid may repeat across locations (330 do), never inside one: the EVSE key
        # is (location id, uid).
        _unique([e.uid for e in self.evses], "EVSE uid")
        return self


class DynamicConnector(OcpiModel):
    id: str = Field(min_length=1)
    tariffs: list[Tariff] = Field(default_factory=list, alias="_openapiTariffs")


class DynamicEvse(OcpiModel):
    uid: str = Field(min_length=1)
    evse_id: str | None = None
    status: EvseStatus
    connectors: list[DynamicConnector] = Field(default_factory=list)
    last_updated: UtcDateTime

    @model_validator(mode="after")
    def _connector_ids_unique(self) -> DynamicEvse:
        _unique([c.id for c in self.connectors], "connector id")
        return self


class DynamicLocation(OcpiModel):
    country_code: str
    party_id: str
    id: str = Field(min_length=1)
    name: str | None = None
    evses: list[DynamicEvse] = Field(default_factory=list)
    last_updated: UtcDateTime

    @model_validator(mode="after")
    def _evse_uids_unique(self) -> DynamicLocation:
        _unique([e.uid for e in self.evses], "EVSE uid")
        return self
