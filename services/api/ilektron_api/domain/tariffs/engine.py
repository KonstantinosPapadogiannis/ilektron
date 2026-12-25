"""M1 tariff engine (OCPI 2.2.1), features.md §M1 and plan §Φ2.

For each dimension (ENERGY, TIME, PARKING_TIME, FLAT) the first tariff element whose
restrictions hold wins. A session that crosses a time-of-use boundary (e.g. a cheaper
rate after 23:00) splits into periods at that boundary: the session's minutes are cut
at every minute a different element becomes active for ENERGY, energy is spread
linearly across those minutes (unless a power profile is given, not modeled here), and
each period is priced at its own element before the pieces are summed. TIME and
PARKING_TIME prices are per hour (ADR 0013), and parking starts when charging ends.
``step_size`` then rounds a dimension's *session total* up, using the step of the
element active at the session's end (ADR 0008) -- once for ENERGY and once for TIME
and PARKING_TIME together, so when priced parking follows charging only the parking
total is rounded; never per period. VAT is per component. Every amount is worked out
exactly, as a ``Fraction``, and only what the engine returns is rounded half up to the
cent (ADR 0030): the net, the total, the VAT as their difference, and breakdown lines
that add up to the net.

Time-of-day restrictions are read on the clock ``start_at`` carries: the callers hand it
over in the station's zone (the cost router, the ranking), and the engine compares its
wall-clock time, whatever kind of ``tzinfo`` it has.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any

from ilektron_api.domain.tariffs.model import ComponentAmount, SessionEstimate, SessionInput
from ilektron_api.domain.tariffs.restrictions import TariffElementRule
from ilektron_api.domain.tariffs.vat import is_high_vat_energy, normalize_vat

_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = 3600
_WH_IN_KWH = Fraction(1, 1000)


@dataclass
class _Period:
    start_at: datetime
    minutes: int
    element: TariffElementRule


@dataclass(frozen=True)
class _Line:
    """A breakdown line before rounding: its exact amount and its VAT rate."""

    type: str
    amount: Fraction
    vat_rate: Decimal | None


def _exact(value: Any) -> Fraction:
    """An OCPI number (a string in the registry's JSON, or a ``Decimal``) as an exact
    ratio. Through ``str`` so that a float, should one appear, keeps its decimal digits
    rather than its binary expansion."""
    return Fraction(str(value))


def _active_element(
    elements: list[TariffElementRule], component_type: str, local_time: time
) -> TariffElementRule | None:
    for element in elements:
        if not element.restrictions.applies_at(local_time):
            continue
        if any(pc["type"] == component_type for pc in element.price_components):
            return element
    return None


def _component(element: TariffElementRule, component_type: str) -> dict[str, Any]:
    return next(pc for pc in element.price_components if pc["type"] == component_type)


def _split_into_periods(
    elements: list[TariffElementRule], component_type: str, start_at: datetime, total_minutes: int
) -> list[_Period]:
    """Cut ``[start_at, start_at + total_minutes)`` at every minute boundary where the
    active element for ``component_type`` changes."""
    periods: list[_Period] = []
    elapsed = 0
    while elapsed < total_minutes:
        instant = start_at + timedelta(minutes=elapsed)
        element = _active_element(elements, component_type, instant.time())
        if element is None:
            elapsed += 1
            continue
        run = 1
        while elapsed + run < total_minutes:
            next_instant = start_at + timedelta(minutes=elapsed + run)
            if _active_element(elements, component_type, next_instant.time()) is not element:
                break
            run += 1
        periods.append(_Period(start_at=instant, minutes=run, element=element))
        elapsed += run
    return periods


def _round_dimension_total(raw_total: Fraction, step_size: Any, unit: Fraction) -> Fraction:
    """Round the dimension's session total up to ``step_size`` units (ADR 0008)."""
    if not step_size:
        return raw_total
    step = _exact(step_size) * unit
    if step <= 0:
        return raw_total
    return math.ceil(raw_total / step) * step


def _price_time_like_dimension(
    elements: list[TariffElementRule],
    component_type: str,
    start_at: datetime,
    total_minutes: int,
    *,
    round_to_step: bool = True,
) -> _Line | None:
    """Price ``TIME`` or ``PARKING_TIME``. OCPI defines both as "defined in hours,
    step_size multiplier: 1 second" (TariffDimensionType), so a price is per hour and
    the step rounds whole seconds (ADR 0013). ``round_to_step=False`` bills the time
    as it is, for charging followed by priced parking (ADR 0008)."""
    periods = _split_into_periods(elements, component_type, start_at, total_minutes)
    if not periods:
        return None
    # Bill by the element active at the session's end (ADR 0008's "last active element").
    billing_element = periods[-1].element
    billing_component = _component(billing_element, component_type)
    vat_rate = normalize_vat(billing_component.get("vat"))

    raw_seconds = Fraction(sum(p.minutes for p in periods) * _SECONDS_PER_MINUTE)
    billed_seconds = raw_seconds
    if round_to_step:
        billed_seconds = _round_dimension_total(
            raw_seconds, billing_component.get("step_size"), Fraction(1)
        )
    extra_seconds = billed_seconds - raw_seconds

    price_seconds = Fraction(0)
    for period in periods:
        component = _component(period.element, component_type)
        seconds = Fraction(period.minutes * _SECONDS_PER_MINUTE)
        if period is periods[-1]:
            seconds += extra_seconds
        price_seconds += seconds * _exact(component["price"])

    return _Line(type=component_type, amount=price_seconds / _SECONDS_PER_HOUR, vat_rate=vat_rate)


def _price_energy(
    elements: list[TariffElementRule], session: SessionInput
) -> tuple[_Line | None, bool]:
    if session.kwh <= 0 or session.minutes <= 0:
        return None, False
    periods = _split_into_periods(elements, "ENERGY", session.start_at, session.minutes)
    if not periods:
        return None, False
    total_minutes = sum(p.minutes for p in periods)

    billing_element = periods[-1].element
    billing_component = _component(billing_element, "ENERGY")
    vat_rate = normalize_vat(billing_component.get("vat"))
    high_vat_flag = is_high_vat_energy("ENERGY", vat_rate)

    # Energy is spread linearly across the session's minutes (no power profile given).
    raw_kwh = _exact(session.kwh)
    billed_kwh = _round_dimension_total(raw_kwh, billing_component.get("step_size"), _WH_IN_KWH)
    extra_kwh = billed_kwh - raw_kwh

    amount = Fraction(0)
    for period in periods:
        component = _component(period.element, "ENERGY")
        period_kwh = raw_kwh * Fraction(period.minutes, total_minutes)
        if period is periods[-1]:
            period_kwh += extra_kwh
        amount += period_kwh * _exact(component["price"])

    return _Line(type="ENERGY", amount=amount, vat_rate=vat_rate), high_vat_flag


def _price_limit(tariff: dict[str, Any], key: str, basis: str) -> Fraction | None:
    """Read ``tariff[key][basis]`` (``min_price``/``max_price``, ``excl_vat``/``incl_vat``,
    OCPI 2.2.1 `Tariff` object fields, ADR 0014) exactly, or ``None`` if absent."""
    limit = tariff.get(key)
    if not limit or limit.get(basis) is None:
        return None
    return _exact(limit[basis])


def _clamp(amount: Fraction, tariff: dict[str, Any], basis: str) -> Fraction:
    """Hold ``amount`` to the tariff's ``min_price``/``max_price`` on ``basis``; the
    minimum wins over a maximum set below it (ADR 0014)."""
    min_limit = _price_limit(tariff, "min_price", basis)
    max_limit = _price_limit(tariff, "max_price", basis)
    if min_limit is not None:
        amount = max(amount, min_limit)
    if max_limit is not None:
        amount = min(amount, max_limit)
    return amount


def _apply_excl_vat_cap(
    lines: list[_Line], net: Fraction, tariff: dict[str, Any]
) -> tuple[list[_Line], Fraction, bool]:
    """Clamp ``net`` to ``min_price``/``max_price`` excl_vat (ADR 0014), scaling every
    line by the same ratio so the lines still sum to the capped net."""
    capped_net = _clamp(net, tariff, "excl_vat")
    if capped_net == net:
        return lines, net, False
    if net == 0:
        return [*lines, _Line(type="CAP", amount=capped_net, vat_rate=None)], capped_net, True
    ratio = capped_net / net
    scaled = [_Line(type=c.type, amount=c.amount * ratio, vat_rate=c.vat_rate) for c in lines]
    return scaled, capped_net, True


def _cents(amount: Fraction) -> int:
    """``amount`` in whole cents, ``ROUND_HALF_UP``: a half cent rounds away from zero."""
    rounded = math.floor(abs(amount) * 100 + Fraction(1, 2))
    return rounded if amount >= 0 else -rounded


def _money(cents: int) -> Decimal:
    """Whole cents as a ``Decimal`` with two places, ``0.00`` included."""
    return Decimal(cents).scaleb(-2)


def _breakdown_in_cents(lines: list[_Line], net_cents: int) -> list[ComponentAmount]:
    """Lines in cents that add up to ``net_cents`` (largest remainder method): floor
    each line to the cent, then give one cent each to the lines with the largest
    remainders until the net is reached, the earlier line first on a tie. At most one
    cent per line is ever missing, since the net is the rounded sum of the lines."""
    floors = [math.floor(line.amount * 100) for line in lines]
    remainders = [line.amount * 100 - floor for line, floor in zip(lines, floors, strict=True)]
    missing = net_cents - sum(floors)
    # sorted() is stable, also with reverse=True: equal remainders keep their order.
    for index in sorted(range(len(lines)), key=lambda i: remainders[i], reverse=True)[:missing]:
        floors[index] += 1
    return [
        ComponentAmount(
            type=line.type,
            amount=_money(cents),
            vat_rate=line.vat_rate,
            vat_declared=line.vat_rate is not None,
        )
        for line, cents in zip(lines, floors, strict=True)
    ]


def estimate_session_cost(tariff: dict[str, Any], session: SessionInput) -> SessionEstimate:
    elements = [TariffElementRule.from_raw(e) for e in tariff["elements"]]

    lines: list[_Line] = []

    energy_line, high_vat_energy_flag = _price_energy(elements, session)
    if energy_line is not None:
        lines.append(energy_line)

    # Parking starts when charging ends, and its elements are read at that time.
    parking_line = None
    if session.parking_minutes > 0:
        parking_line = _price_time_like_dimension(
            elements,
            "PARKING_TIME",
            session.start_at + timedelta(minutes=session.minutes),
            session.parking_minutes,
        )

    if session.minutes > 0:
        # OCPI applies step_size "once for PARKING_TIME and TIME combined": when priced
        # parking follows, the step rounds the parking total alone (ADR 0008).
        time_line = _price_time_like_dimension(
            elements,
            "TIME",
            session.start_at,
            session.minutes,
            round_to_step=parking_line is None,
        )
        if time_line is not None:
            lines.append(time_line)

    if parking_line is not None:
        lines.append(parking_line)

    flat_element = _active_element(elements, "FLAT", session.start_at.time())
    if flat_element is not None:
        component = _component(flat_element, "FLAT")
        lines.append(
            _Line(
                type="FLAT",
                amount=_exact(component["price"]),
                vat_rate=normalize_vat(component.get("vat")),
            )
        )

    raw_net = sum((line.amount for line in lines), Fraction(0))
    lines, raw_net, net_capped = _apply_excl_vat_cap(lines, raw_net, tariff)
    raw_vat = sum(
        (line.amount * _exact(line.vat_rate) / 100 for line in lines if line.vat_rate is not None),
        Fraction(0),
    )

    # Round only what is returned (ADR 0030): the net, and the net plus VAT once, so
    # the total is the exact amount rounded and the VAT is whatever it adds to the net.
    net_cents = _cents(raw_net)
    uncapped_total_cents = _cents(raw_net + raw_vat)
    # The incl_vat clamp works on the rounded total and is rounded again, since an
    # OCPI limit may carry four decimals; it never rewrites net, VAT or lines (ADR 0014).
    total_cents = _cents(_clamp(Fraction(uncapped_total_cents, 100), tariff, "incl_vat"))

    return SessionEstimate(
        net=_money(net_cents),
        vat=_money(uncapped_total_cents - net_cents),
        total=_money(total_cents),
        vat_declared=any(line.vat_rate is not None for line in lines),
        high_vat_energy_flag=high_vat_energy_flag,
        breakdown=_breakdown_in_cents(lines, net_cents),
        price_capped=net_capped or total_cents != uncapped_total_cents,
    )
