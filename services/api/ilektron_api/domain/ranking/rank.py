# ruff: noqa: RUF002, RUF003 -- the brief's formula (× and λ), not look-alike Latin letters.
"""M2: the charging options around an origin, in order of generalized cost
(features.md §M2, ADR 0026).

    C = price + VOT × (drive + wait + charge minutes) / 60 + λ_detour × drive km

The brief's fourth term, λ_rel × (1 − uptime), waits for M5's uptime history; until then
reliability is not priced. Every minute is whole and rounded up, so the explanation's
arithmetic adds up to the cent.

Two steps, so that only stations worth driving to are routed. ``screen`` keeps the
stations with a connector the car can charge on, that is in service and that the request
may use, and leaves out a station whose point was found by hand to be somewhere else
(ADR 0033): a road to it would end at the wrong place. ``rank`` takes the roads to the
rest, prices each connector with the M1 engine and puts each station's best connector
in order. Unknowns are never priced in: a busy or
unknown connector's wait and a connector without a tariff's price stay unknown, and such
options rank after every option that has them (the tiers of the order key).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import ceil
from typing import Any, Literal

from ilektron_api.domain.ranking.charging import Charge, Connector, Losses, Vehicle, charge
from ilektron_api.domain.ranking.explain import Explanation, Side, explain
from ilektron_api.domain.ranking.hours import OpeningStatus, opening_status, zone_of
from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionEstimate, SessionInput

Stage = Literal[
    "incompatible", "out_of_service", "restricted", "position_doubt", "unreachable", "closed"
]
# In the order a station goes through them; it is counted at the first one it fails. A
# doubtful point comes after the connectors, so that it counts only the stations the car
# could have charged at.
STAGES: tuple[Stage, ...] = (
    "incompatible",
    "out_of_service",
    "restricted",
    "position_doubt",
    "unreachable",
    "closed",
)
Doubt = Literal["position", "address"]

# Effective statuses (N1): these cannot charge at all. AVAILABLE waits nothing; any other
# (CHARGING, BLOCKED, RESERVED, UNKNOWN, a stale operator's included) waits an unknown time.
OUT_OF_SERVICE = frozenset({"OUTOFORDER", "INOPERATIVE", "PLANNED", "REMOVED"})
# OCPI parking restrictions: not open to any driver, and not for a car at all.
NOT_PUBLIC = frozenset({"CUSTOMERS", "DISABLED"})
NOT_FOR_CARS = frozenset({"MOTORCYCLES"})
CURRENCY = "EUR"

_CENTS = Decimal("0.01")


@dataclass(frozen=True)
class Plug:
    """A connector as the ranking sees it: its EVSE's effective status and parking
    restrictions, and its current tariffs by ``connector_tariffs.position``."""

    connector_id: int
    evse_id: int
    standard: str
    power_type: str
    kw: float | None
    status: str
    stale: bool
    parking_restrictions: tuple[str, ...]
    tariff_ids: tuple[int, ...]


@dataclass(frozen=True)
class Site:
    id: str
    name: str | None
    address: str
    city: str
    lat: float
    lon: float
    brand: str | None
    time_zone: str | None
    opening_times: Mapping[str, Any] | None
    plugs: tuple[Plug, ...]
    # An open position or address doubt on the station (ADR 0033); a position doubt leaves
    # it out, an address doubt only travels with it to the answer.
    doubt: Doubt | None = None


@dataclass(frozen=True)
class Leg:
    """The road from the origin to a station: one way, by car."""

    seconds: float
    metres: float


@dataclass(frozen=True)
class Weights:
    vot_eur_h: Decimal
    detour_eur_km: Decimal


@dataclass(frozen=True)
class Query:
    vehicle: Vehicle
    soc_from: int
    soc_to: int
    departure_at: datetime
    weights: Weights
    losses: Losses
    sockets: frozenset[str] | None  # registry standards, or None for every socket
    public_only: bool
    limit: int

    def __post_init__(self) -> None:
        if self.departure_at.tzinfo is None:
            raise ValueError("departure_at must be an aware datetime")


@dataclass(frozen=True)
class Candidate:
    site: Site
    plugs: tuple[tuple[Plug, Charge], ...]


@dataclass(frozen=True)
class Screen:
    considered: int
    candidates: tuple[Candidate, ...]
    excluded: Mapping[Stage, int]


@dataclass(frozen=True)
class Price:
    """The session's total with VAT under each current tariff: the least and the most."""

    low_eur: Decimal
    high_eur: Decimal
    tariffs: int
    vat_declared: bool  # every tariff declares its VAT; otherwise a total may lack it


@dataclass(frozen=True)
class Option:
    site: Site
    plug: Plug
    charge: Charge
    drive_minutes: int
    drive_metres: int
    wait_minutes: int | None
    charge_minutes: int
    arrive_at: datetime
    opening: OpeningStatus
    price: Price | None
    money_eur: Decimal | None  # the dearest total plus λ_detour × km
    cost_eur: Decimal | None  # C, to the cent, when the wait and the price are known

    @property
    def minutes(self) -> int | None:
        if self.wait_minutes is None:
            return None
        return self.drive_minutes + self.wait_minutes + self.charge_minutes


@dataclass(frozen=True)
class Ranking:
    considered: int
    excluded: Mapping[Stage, int]
    options: tuple[Option, ...]
    explanation: Explanation | None


def _whole(minutes: float) -> int:
    """Rounded up, past float noise: 48.0000000001 minutes is 48."""
    return ceil(round(minutes, 6))


def screen(sites: Sequence[Site], query: Query) -> Screen:
    excluded = dict.fromkeys(STAGES, 0)
    charges: dict[Connector, Charge | None] = {}
    candidates: list[Candidate] = []
    for site in sites:
        usable: list[tuple[Plug, Charge]] = []
        reached = 0  # index in STAGES of the furthest stage any connector got to
        for plug in site.plugs:
            connector = Connector(plug.standard, plug.power_type, plug.kw)
            if connector not in charges:
                charges[connector] = charge(
                    query.vehicle, connector, query.soc_from, query.soc_to, query.losses
                )
            planned = charges[connector]
            if planned is None or (
                query.sockets is not None and plug.standard not in query.sockets
            ):
                continue
            reached = max(reached, 1)
            if plug.status in OUT_OF_SERVICE:
                continue
            reached = max(reached, 2)
            parking = set(plug.parking_restrictions)
            if parking & NOT_FOR_CARS or (query.public_only and parking & NOT_PUBLIC):
                continue
            usable.append((plug, planned))
        if not usable:
            excluded[STAGES[reached]] += 1
        elif site.doubt == "position":
            excluded["position_doubt"] += 1
        else:
            candidates.append(Candidate(site, tuple(usable)))
    return Screen(considered=len(sites), candidates=tuple(candidates), excluded=excluded)


def _timed(tariff: Mapping[str, Any]) -> bool:
    """Whether the tariff's price depends on the time of day (the only restriction M1
    evaluates)."""
    for element in tariff["elements"]:
        restrictions = element.get("restrictions") or {}
        if restrictions.get("start_time") or restrictions.get("end_time"):
            return True
    return False


class _Prices:
    """M1 per tariff, once per tariff, energy and minutes: the engine walks the session
    minute by minute, and most stations around an origin share a few ratings and
    tariffs. The local start is part of the key only for a time-of-use tariff."""

    def __init__(self, tariffs: Mapping[int, Mapping[str, Any]]) -> None:
        self._tariffs = tariffs
        self._memo: dict[tuple[int, Decimal, int, datetime | None], SessionEstimate] = {}

    def price(
        self, tariff_ids: Sequence[int], kwh: Decimal, minutes: int, start: datetime
    ) -> Price | None:
        estimates: list[SessionEstimate] = []
        for tariff_id in tariff_ids:
            tariff = self._tariffs[tariff_id]
            if tariff["currency"] != CURRENCY:
                return None
            # The engine reads the wall clock: 07:40 in Athens and 05:40 in Lisbon are
            # one instant, and equal as aware datetimes, but not one price.
            wall = start.replace(tzinfo=None) if _timed(tariff) else None
            key = (tariff_id, kwh, minutes, wall)
            if key not in self._memo:
                session = SessionInput(kwh=kwh, minutes=minutes, start_at=start)
                self._memo[key] = estimate_session_cost(dict(tariff), session)
            estimates.append(self._memo[key])
        if not estimates:
            return None
        totals = [e.total for e in estimates]
        return Price(
            low_eur=min(totals),
            high_eur=max(totals),
            tariffs=len(totals),
            vat_declared=all(e.vat_declared for e in estimates),
        )


def _option(
    site: Site, plug: Plug, planned: Charge, leg: Leg, prices: _Prices, query: Query
) -> Option | None:
    drive_minutes = _whole(leg.seconds / 60)
    drive_metres = round(leg.metres)
    charge_minutes = _whole(planned.minutes)
    arrive_at = query.departure_at + timedelta(minutes=drive_minutes)
    leave_at = arrive_at + timedelta(minutes=charge_minutes)
    opening = opening_status(site.opening_times, site.time_zone, arrive_at, leave_at)
    if opening == "closed":
        return None
    wait_minutes = 0 if plug.status == "AVAILABLE" else None
    # M1 reads time-of-use restrictions in the station's local time (OCPI).
    start = arrive_at.astimezone(zone_of(site.time_zone))
    kwh = Decimal(f"{planned.kwh_billed:.3f}")
    price = prices.price(plug.tariff_ids, kwh, charge_minutes, start)
    weights = query.weights
    money = None
    if price is not None:
        money = price.high_eur + weights.detour_eur_km * Decimal(drive_metres) / 1000
    cost = None
    if money is not None and wait_minutes is not None:
        minutes = drive_minutes + wait_minutes + charge_minutes
        cost = (money + weights.vot_eur_h * minutes / 60).quantize(_CENTS, rounding=ROUND_HALF_UP)
    return Option(
        site=site,
        plug=plug,
        charge=planned,
        drive_minutes=drive_minutes,
        drive_metres=drive_metres,
        wait_minutes=wait_minutes,
        charge_minutes=charge_minutes,
        arrive_at=arrive_at,
        opening=opening,
        price=price,
        money_eur=money,
        cost_eur=cost,
    )


def _order(option: Option, weights: Weights) -> tuple[bool, bool, Decimal, int, str, int]:
    """Known waits first, then known prices; within a tier C, or the part of it that is
    known (as 60 × C, exact in Decimal); then the shorter drive, then the ids."""
    price = option.price.high_eur if option.price is not None else Decimal(0)
    money = price + weights.detour_eur_km * Decimal(option.drive_metres) / 1000
    minutes = option.drive_minutes + (option.wait_minutes or 0) + option.charge_minutes
    return (
        option.wait_minutes is None,
        option.price is None,
        money * 60 + weights.vot_eur_h * minutes,
        option.drive_metres,
        option.site.id,
        option.plug.connector_id,
    )


def _side(option: Option) -> Side | None:
    if option.money_eur is None or option.minutes is None:
        return None
    return Side(money_eur=option.money_eur, minutes=option.minutes)


def _explanation(options: Sequence[Option], vot_eur_h: Decimal) -> Explanation | None:
    if len(options) < 2:
        return None
    first, second = _side(options[0]), _side(options[1])
    if first is None or second is None:
        return None
    name = options[0].site.name or options[0].site.address
    label = {"el": f"σταθμός «{name}»", "en": name}
    return explain(first, second, vot_eur_h=vot_eur_h, label=label)


def rank(
    screened: Screen,
    legs: Mapping[str, Leg | None],
    tariffs: Mapping[int, Mapping[str, Any]],
    query: Query,
) -> Ranking:
    """``legs`` holds a road for every candidate the router reached; one it lacks, or
    holds as None, is unreachable."""
    excluded = dict(screened.excluded)
    prices = _Prices(tariffs)
    best: list[Option] = []
    for candidate in screened.candidates:
        leg = legs.get(candidate.site.id)
        if leg is None:
            excluded["unreachable"] += 1
            continue
        options = [
            option
            for plug, planned in candidate.plugs
            if (option := _option(candidate.site, plug, planned, leg, prices, query)) is not None
        ]
        if not options:
            excluded["closed"] += 1
            continue
        best.append(min(options, key=lambda o: _order(o, query.weights)))
    best.sort(key=lambda o: _order(o, query.weights))
    top = tuple(best[: query.limit])
    return Ranking(
        considered=screened.considered,
        excluded=excluded,
        options=top,
        explanation=_explanation(top, query.weights.vot_eur_h),
    )
