# ruff: noqa: RUF002 -- the formula and Greek text, not Latin letters.
"""Does the charge cover the drive? ``E = km × (kWh/100 km) / 100 × (1 + margin)`` against
the energy above the floor, ``usable × (soc_from − soc_min) / 100`` (features.md §M3).

The arithmetic is exact (Decimal): the brief's golden figures, 48.875 and 61.6 kWh, come
out as written. The floor and the margin are assumptions the answer states; what is
derived from them is rounded down, so the fit never promises more than it has.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

_METRE = _WH = Decimal("0.001")
_TENTH = Decimal("0.1")


@dataclass(frozen=True)
class Fit:
    needed_kwh: Decimal
    available_kwh: Decimal
    fits: bool
    shortfall_kwh: Decimal
    reach_km: Decimal  # how far the energy above the floor drives, with the margin
    arrival_soc: Decimal | None  # % of usable at the end; None when it does not fit


def _d(value: float | int | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _plain(value: Decimal, rounding: str) -> Decimal:
    """To the Wh, without trailing zeros or an exponent: 61.6, 60, 48.875."""
    return Decimal(format(value.quantize(_WH, rounding=rounding).normalize(), "f"))


def needed_kwh(km: Decimal, consumption_kwh_100km: float, margin_pct: int) -> Decimal:
    return km * _d(consumption_kwh_100km) / 100 * (1 + _d(margin_pct) / 100)


def fit(
    *,
    km: Decimal,
    usable_kwh: float,
    consumption_kwh_100km: float,
    soc_from: int,
    soc_min: int,
    margin_pct: int,
) -> Fit:
    usable = _d(usable_kwh)
    needed = needed_kwh(km, consumption_kwh_100km, margin_pct)
    available = max(Decimal(0), usable * (soc_from - soc_min) / 100)
    per_km = needed_kwh(Decimal(1), consumption_kwh_100km, margin_pct)
    reach = (available / per_km).quantize(_METRE, rounding=ROUND_FLOOR)
    fits = needed <= available
    arrival = (
        (soc_min + (available - needed) / usable * 100).quantize(_TENTH, rounding=ROUND_FLOOR)
        if fits
        else None
    )
    return Fit(
        # What is needed rounds up and what is there rounds down, to the Wh.
        needed_kwh=_plain(needed, ROUND_CEILING),
        available_kwh=_plain(available, ROUND_FLOOR),
        fits=fits,
        shortfall_kwh=Decimal(0) if fits else _plain(needed - available, ROUND_CEILING),
        reach_km=reach,
        arrival_soc=arrival,
    )
