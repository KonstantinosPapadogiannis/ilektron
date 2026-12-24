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
total is rounded; never per period. VAT is per component; the final amount alone is
``ROUND_HALF_UP`` to 2 decimals (money stays ``Decimal`` until then).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal
from typing import Any

from ilektron_api.domain.tariffs.model import ComponentAmount, SessionEstimate, SessionInput
from ilektron_api.domain.tariffs.restrictions import TariffElementRule
from ilektron_api.domain.tariffs.vat import is_high_vat_energy, normalize_vat

_CENTS = Decimal("0.01")
_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = Decimal(3600)


@dataclass
class _Period:
    start_at: datetime
    minutes: Decimal
    element: TariffElementRule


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
        element = _active_element(elements, component_type, instant.timetz())
        if element is None:
            elapsed += 1
            continue
        run = 1
        while elapsed + run < total_minutes:
            next_instant = start_at + timedelta(minutes=elapsed + run)
            if _active_element(elements, component_type, next_instant.timetz()) is not element:
                break
            run += 1
        periods.append(_Period(start_at=instant, minutes=Decimal(run), element=element))
        elapsed += run
    return periods


def _round_dimension_total(raw_total: Decimal, step_size: int | None, unit: Decimal) -> Decimal:
    """Round the dimension's session total up to ``step_size`` units (ADR 0008)."""
    if not step_size:
        return raw_total
    step = Decimal(step_size) * unit
    if step <= 0:
        return raw_total
    return (raw_total / step).to_integral_value(rounding=ROUND_UP) * step


def _price_time_like_dimension(
    elements: list[TariffElementRule],
    component_type: str,
    start_at: datetime,
    total_minutes: int,
    *,
    round_to_step: bool = True,
) -> ComponentAmount | None:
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

    raw_seconds = sum((p.minutes for p in periods), Decimal("0")) * _SECONDS_PER_MINUTE
    billed_seconds = raw_seconds
    if round_to_step:
        billed_seconds = _round_dimension_total(
            raw_seconds, billing_component.get("step_size"), Decimal("1")
        )
    extra_seconds = billed_seconds - raw_seconds

    # Sum price x seconds and divide by 3600 once, so a run of periods adds no
    # rounding of its own before the final amount.
    price_seconds = Decimal("0")
    for period in periods:
        component = _component(period.element, component_type)
        seconds = period.minutes * _SECONDS_PER_MINUTE
        if period is periods[-1]:
            seconds += extra_seconds
        price_seconds += seconds * Decimal(component["price"])
    amount = price_seconds / _SECONDS_PER_HOUR

    return ComponentAmount(
        type=component_type, amount=amount, vat_rate=vat_rate, vat_declared=vat_rate is not None
    )


def _price_energy(
    elements: list[TariffElementRule], session: SessionInput
) -> tuple[ComponentAmount | None, bool]:
    if session.kwh <= 0 or session.minutes <= 0:
        return None, False
    periods = _split_into_periods(elements, "ENERGY", session.start_at, session.minutes)
    if not periods:
        return None, False
    total_minutes = sum((p.minutes for p in periods), Decimal("0"))

    billing_element = periods[-1].element
    billing_component = _component(billing_element, "ENERGY")
    vat_rate = normalize_vat(billing_component.get("vat"))
    high_vat_flag = is_high_vat_energy("ENERGY", vat_rate)

    # Energy is spread linearly across the session's minutes (no power profile given).
    raw_kwh = session.kwh
    billed_kwh = _round_dimension_total(
        raw_kwh, billing_component.get("step_size"), Decimal("0.001")
    )
    extra_kwh = billed_kwh - raw_kwh

    amount = Decimal("0")
    for period in periods:
        component = _component(period.element, "ENERGY")
        price = Decimal(component["price"])
        period_kwh = raw_kwh * (period.minutes / total_minutes)
        if period is periods[-1]:
            period_kwh += extra_kwh
        amount += period_kwh * price

    return (
        ComponentAmount(
            type="ENERGY", amount=amount, vat_rate=vat_rate, vat_declared=vat_rate is not None
        ),
        high_vat_flag,
    )


def _price_limit(tariff: dict[str, Any], key: str, basis: str) -> Decimal | None:
    """Read ``tariff[key][basis]`` (``min_price``/``max_price``, ``excl_vat``/``incl_vat``,
    OCPI 2.2.1 `Tariff` object fields, ADR 0014) as a ``Decimal``, or ``None`` if absent."""
    limit = tariff.get(key)
    if not limit or limit.get(basis) is None:
        return None
    return Decimal(str(limit[basis]))


def _apply_excl_vat_cap(
    breakdown: list[ComponentAmount], net: Decimal, tariff: dict[str, Any]
) -> tuple[list[ComponentAmount], Decimal, bool]:
    """Clamp ``net`` to ``min_price``/``max_price`` excl_vat (ADR 0014), scaling every
    component proportionally so the breakdown still sums to the capped net."""
    min_net = _price_limit(tariff, "min_price", "excl_vat")
    max_net = _price_limit(tariff, "max_price", "excl_vat")
    capped_net = net
    if min_net is not None:
        capped_net = max(capped_net, min_net)
    if max_net is not None:
        capped_net = min(capped_net, max_net)
    if capped_net == net:
        return breakdown, net, False
    if net == 0:
        cap_line = ComponentAmount(type="CAP", amount=capped_net, vat_rate=None, vat_declared=False)
        return [*breakdown, cap_line], capped_net, True
    ratio = capped_net / net
    scaled = [
        ComponentAmount(
            type=c.type, amount=c.amount * ratio, vat_rate=c.vat_rate, vat_declared=c.vat_declared
        )
        for c in breakdown
    ]
    return scaled, capped_net, True


def _apply_incl_vat_cap(total: Decimal, tariff: dict[str, Any]) -> tuple[Decimal, bool]:
    """Clamp the VAT-inclusive ``total`` to ``min_price``/``max_price`` incl_vat (ADR
    0014), independently of the excl_vat clamp -- the two bases can bind at different
    points, so this never rewrites ``net``/``vat``/the breakdown."""
    min_total = _price_limit(tariff, "min_price", "incl_vat")
    max_total = _price_limit(tariff, "max_price", "incl_vat")
    capped_total = total
    if min_total is not None:
        capped_total = max(capped_total, min_total)
    if max_total is not None:
        capped_total = min(capped_total, max_total)
    return capped_total, capped_total != total


def estimate_session_cost(tariff: dict[str, Any], session: SessionInput) -> SessionEstimate:
    elements = [TariffElementRule.from_raw(e) for e in tariff["elements"]]

    breakdown: list[ComponentAmount] = []
    high_vat_energy_flag = False

    energy_amount, high_vat_energy_flag = _price_energy(elements, session)
    if energy_amount is not None:
        breakdown.append(energy_amount)

    # Parking starts when charging ends, and its elements are read at that time.
    parking_amount = None
    if session.parking_minutes > 0:
        parking_amount = _price_time_like_dimension(
            elements,
            "PARKING_TIME",
            session.start_at + timedelta(minutes=session.minutes),
            session.parking_minutes,
        )

    if session.minutes > 0:
        # OCPI applies step_size "once for PARKING_TIME and TIME combined": when priced
        # parking follows, the step rounds the parking total alone (ADR 0008).
        time_amount = _price_time_like_dimension(
            elements,
            "TIME",
            session.start_at,
            session.minutes,
            round_to_step=parking_amount is None,
        )
        if time_amount is not None:
            breakdown.append(time_amount)

    if parking_amount is not None:
        breakdown.append(parking_amount)

    flat_element = _active_element(elements, "FLAT", session.start_at.timetz())
    if flat_element is not None:
        component = _component(flat_element, "FLAT")
        vat_rate = normalize_vat(component.get("vat"))
        breakdown.append(
            ComponentAmount(
                type="FLAT",
                amount=Decimal(component["price"]),
                vat_rate=vat_rate,
                vat_declared=vat_rate is not None,
            )
        )

    net = sum((c.amount for c in breakdown), Decimal("0"))
    breakdown, net, net_capped = _apply_excl_vat_cap(breakdown, net, tariff)
    vat_total = sum(
        (c.amount * c.vat_rate / Decimal(100) for c in breakdown if c.vat_rate is not None),
        Decimal("0"),
    )
    vat_declared = any(c.vat_declared for c in breakdown) if breakdown else False
    total = (net + vat_total).quantize(_CENTS, rounding=ROUND_HALF_UP)
    total, total_capped = _apply_incl_vat_cap(total, tariff)

    return SessionEstimate(
        net=net,
        vat=vat_total,
        total=total,
        vat_declared=vat_declared,
        high_vat_energy_flag=high_vat_energy_flag,
        breakdown=breakdown,
        price_capped=net_capped or total_capped,
    )
