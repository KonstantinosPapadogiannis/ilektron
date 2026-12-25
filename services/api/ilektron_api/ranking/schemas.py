"""Request and response shapes for ``POST /api/v1/stations/rank`` (features.md §M2,
ADR 0026).

Money is a decimal string, as in ``/cost/estimate``; powers, energies and coordinates
are numbers. The answer carries every assumption it was ranked on: the weights, the
losses and their source, the road data and its licence.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ilektron_api.bounds import MAX_LAT, MAX_LON, MIN_LAT, MIN_LON
from ilektron_api.domain.ranking.charging import Current, PlanReason
from ilektron_api.domain.ranking.explain import Kind

DEFAULT_RADIUS_KM = 15
MAX_RADIUS_KM = 50
DEFAULT_LIMIT = 6
MAX_LIMIT = 20
MAX_VOT_EUR_H = 500
MAX_DETOUR_EUR_KM = 10

# The sockets a vehicle port takes, by the labels ``/stations/summary`` uses.
SocketLabel = Literal["T2", "T2_COMBO", "CHADEMO"]

Assumption = Literal[
    "departure_now",  # the drive starts at the request's time
    "soc_from_at_plug_in",  # the drive to the station uses no charge
    "leaves_when_charged",  # no parking time after the charge is priced
    "reliability_not_priced",  # no uptime term until M5 has an uptime history
    "dc_curve_estimated",  # the vehicle's DC curve is the source's default, not measured
]


class RankWeights(BaseModel):
    """Either weight left out is the one ``config/ranking.yaml`` sets."""

    model_config = ConfigDict(extra="forbid")

    vot_eur_h: Annotated[
        Decimal | None,
        Field(ge=0, le=MAX_VOT_EUR_H, decimal_places=2, description="Value of time, €/hour."),
    ] = None
    detour_eur_km: Annotated[
        Decimal | None,
        Field(
            ge=0,
            le=MAX_DETOUR_EUR_KM,
            decimal_places=3,
            description="Cost of each kilometre driven to the station, €/km.",
        ),
    ] = None


class RankRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: UUID
    lat: float = Field(ge=MIN_LAT, le=MAX_LAT, description="The origin, WGS84.")
    lon: float = Field(ge=MIN_LON, le=MAX_LON, description="The origin, WGS84.")
    soc_from: int = Field(ge=0, le=99, description="State of charge at plug-in, % of usable.")
    soc_to: int = Field(ge=1, le=100, description="State of charge to charge to.")
    radius_km: int = Field(
        DEFAULT_RADIUS_KM, ge=1, le=MAX_RADIUS_KM, description="Stations within this distance."
    )
    limit: int = Field(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Options to return.")
    sockets: list[SocketLabel] | None = Field(
        None, min_length=1, description="Only these sockets; every socket when left out."
    )
    public_only: bool = Field(
        True, description="Leave out connectors for customers only or for disabled drivers."
    )
    weights: RankWeights | None = None

    @model_validator(mode="after")
    def _charges_upwards(self) -> RankRequest:
        if self.soc_to <= self.soc_from:
            raise ValueError("soc_to must be above soc_from")
        return self


class RankVehicleOut(BaseModel):
    id: UUID
    brand: str
    model: str
    variant: str | None
    usable_kwh: float
    dc_curve_is_default: bool


class OriginOut(BaseModel):
    lat: float
    lon: float


class PlansOut(BaseModel):
    """Why the vehicle has no AC or no DC plan; null where it has one (ADR 0024)."""

    ac: PlanReason | None
    dc: PlanReason | None


class WeightsOut(BaseModel):
    vot_eur_h: Decimal
    detour_eur_km: Decimal


class ExcludedOut(BaseModel):
    """Stations within the radius left out, each counted once, at the furthest stage one
    of its connectors reached: no connector the car can use, none in service, none open
    to the driver, its point found by hand not to be where the station is (ADR 0033), no
    road to it, closed while it would charge. A station with a doubtful point is counted
    there only when the car could have charged at it; otherwise at the earlier stage."""

    incompatible: int
    out_of_service: int
    restricted: int
    position_doubt: int
    unreachable: int
    closed: int


class HoursPeriodOut(BaseModel):
    weekday: int = Field(ge=1, le=7, description="ISO weekday: 1 is Monday, 7 is Sunday.")
    begin: str = Field(description="Local time, HH:MM.")
    end: str = Field(
        description="Local time, HH:MM: 23:59 is the end of the day, and an end before"
        " the begin runs past midnight."
    )


class StationHoursOut(BaseModel):
    """The station's week in its own time zone, from the registry's opening_times."""

    always: bool = Field(description="Open every minute of the week; regular is then empty.")
    regular: list[HoursPeriodOut] = Field(description="By weekday, then by time.")


class RankStationOut(BaseModel):
    id: str
    name: str | None
    brand: str | None
    address: str
    city: str
    lat: float
    lon: float
    hours: StationHoursOut | None = Field(
        description="Null when the registry gives no week, or one with a period that cannot"
        " be read: a day left out of a list of hours reads as a closed day."
    )
    doubt: Literal["address"] | None = Field(
        description="address: the point is right but the address or the town the operator"
        " states is not (ADR 0033). A station whose point is in doubt is never an option."
    )


class RankConnectorOut(BaseModel):
    id: int
    evse_id: int
    socket: str = Field(description="The label /stations/summary uses, e.g. T2_COMBO.")
    standard: str
    current: Current
    kw: float = Field(description="The connector's rating.")
    status: str = Field(description="The EVSE's effective status (N1).")
    stale: bool


class DriveOut(BaseModel):
    minutes: int
    metres: int


class ChargeOut(BaseModel):
    minutes: int
    kw: float = Field(description="The session's average power at the plug.")
    kwh_billed: float = Field(description="What the connector meters: stored / (1 - loss).")
    loss: float


class PriceOut(BaseModel):
    """The session's total with VAT under each current tariff of the connector."""

    low: Decimal
    high: Decimal
    currency: Literal["EUR"]
    tariffs: int
    vat_declared: bool = Field(description="Every tariff declares its VAT.")


class RankOptionOut(BaseModel):
    rank: int
    station: RankStationOut
    connector: RankConnectorOut
    drive: DriveOut
    wait_minutes: int | None = Field(description="0 when AVAILABLE; otherwise unknown.")
    charge: ChargeOut
    minutes: int | None = Field(description="Drive, wait and charge; unknown with the wait.")
    arrive_at: datetime
    opening: Literal["open", "unknown"]
    price: PriceOut | None = Field(description="Unknown without a current tariff in euros.")
    money_eur: Decimal | None = Field(description="The dearest total plus the per-km cost.")
    cost_eur: Decimal | None = Field(
        description="The generalized cost C; unknown with the wait or the price."
    )


class LocalizedText(BaseModel):
    el: str
    en: str


class ExplanationOut(BaseModel):
    """Why the first option beats the second, from a template."""

    kind: Kind
    extra_cost_eur: Decimal
    minutes_saved: int
    vot_eur_h: Decimal
    time_value_eur: Decimal
    gain_eur: Decimal
    text: LocalizedText


class LossBandOut(BaseModel):
    from_kw: float
    fraction: float


class SourceOut(BaseModel):
    title: str
    publisher: str
    url: str
    published: date


class LossesOut(BaseModel):
    ac: list[LossBandOut] = Field(description="The AC loss from each power up to the next.")
    dc: float
    source: SourceOut


class RoadDataOut(BaseModel):
    source: str
    licence: str
    licence_url: str
    as_of: AwareDatetime


class RankOut(BaseModel):
    vehicle: RankVehicleOut
    origin: OriginOut
    departure_at: datetime
    soc_from: int
    soc_to: int
    radius_km: int
    energy_kwh: float = Field(description="The energy the battery stores.")
    plans: PlansOut
    weights: WeightsOut
    stations_considered: int
    excluded: ExcludedOut
    options: list[RankOptionOut]
    explanation: ExplanationOut | None = Field(
        description="When the first two options have known prices and minutes."
    )
    assumptions: list[Assumption]
    losses: LossesOut
    road_data: RoadDataOut
