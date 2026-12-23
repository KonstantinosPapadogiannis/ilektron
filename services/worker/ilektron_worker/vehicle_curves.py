"""Sums over a DC charging curve, for ``config/vehicles_corrections.yaml`` (ADR 0023).

``charge_minutes`` is ``chargeMinutes`` of ``apps/web/src/lib/charging.ts``: one-percent
steps, power taken at the middle of each, no losses, the charger never the limit.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from ilektron_worker.vehicle_rows import CurvePoint, VehiclesError

# A fitted curve ends at this share of the peak, as the source's own formula curves do.
FITTED_END = 0.2

# The source's two formula shapes: (SoC, share of the peak). 291 curves follow one of them
# exactly, for makes from Abarth to Volkswagen, without being marked as generic.
FORMULA_SHAPES = (
    ((0, 1.0), (50, 1.0), (80, 0.6), (100, 0.3)),
    ((0, 1.0), (50, 1.0), (80, 0.5), (100, 0.2)),
)
SHARE_TOLERANCE = 0.0051


@dataclass(frozen=True)
class ChargeTime:
    """The maker's own DC charge time."""

    from_soc: int
    to_soc: int
    minutes: float


def _power_at(curve: Sequence[CurvePoint], soc: float) -> float:
    if soc <= curve[0].soc:
        return curve[0].kw
    for a, b in pairwise(curve):
        if soc <= b.soc:
            return a.kw + (b.kw - a.kw) * (soc - a.soc) / (b.soc - a.soc)
    return curve[-1].kw


def charge_minutes(
    curve: Sequence[CurvePoint], usable_kwh: float, from_soc: int, to_soc: int
) -> float:
    step_kwh = usable_kwh / 100
    return sum(step_kwh / _power_at(curve, s + 0.5) * 60 for s in range(from_soc, to_soc))


def _held_to(peak_kw: float, soc: float) -> tuple[CurvePoint, ...]:
    """The peak up to ``soc``, then a straight line to ``FITTED_END`` of it at 100 %."""
    return (
        CurvePoint(soc=0, kw=peak_kw),
        CurvePoint(soc=soc, kw=peak_kw),
        CurvePoint(soc=100, kw=round(FITTED_END * peak_kw, 1)),
    )


def _bent_from(peak_kw: float, soc: int, bend: float) -> tuple[CurvePoint, ...]:
    """The peak up to ``soc``, then a fall that is steep first (``bend`` 1 is the line)."""
    falls = [soc, *range(soc - soc % 5 + 5, 101, 5)]
    shares = [FITTED_END + (1 - FITTED_END) * ((100 - s) / (100 - soc)) ** bend for s in falls]
    points = [
        CurvePoint(soc=s, kw=round(peak_kw * k, 1)) for s, k in zip(falls, shares, strict=True)
    ]
    return tuple(points if soc == 0 else [CurvePoint(soc=0, kw=peak_kw), *points])


# Above this the car would be at a fifth of its peak for most of the charge.
BEND_MAX = 4.0


def fitted_curve(peak_kw: float, usable_kwh: float, time: ChargeTime) -> tuple[CurvePoint, ...]:
    """An estimate from two official numbers, the peak and a charge time: the SoC up to
    which the peak holds is solved so that the sum equals the time. Where the time is
    longer even with the peak held only to the SoC the maker starts from, the fall after
    it bends instead."""

    def minutes(curve: Sequence[CurvePoint]) -> float:
        return charge_minutes(curve, usable_kwh, time.from_soc, time.to_soc)

    def solve(shape: Callable[[float], tuple[CurvePoint, ...]], slow: float, fast: float) -> float:
        while abs(fast - slow) > 0.001:
            middle = (slow + fast) / 2
            if minutes(shape(middle)) > time.minutes:
                slow = middle
            else:
                fast = middle
        return fast

    def held(soc: float) -> tuple[CurvePoint, ...]:
        return _held_to(peak_kw, soc)

    def bent(bend: float) -> tuple[CurvePoint, ...]:
        return _bent_from(peak_kw, time.from_soc, bend)

    fastest, line, slowest = minutes(held(99)), minutes(bent(1)), minutes(bent(BEND_MAX))
    if time.minutes < fastest:
        raise VehiclesError(
            f"{usable_kwh:g} kWh take {fastest:.1f} minutes at the peak of {peak_kw:g} kW,"
            f" more than the {time.minutes:g} given"
        )
    if time.minutes > slowest:
        raise VehiclesError(
            f"a fitted curve gives at most {slowest:.1f} minutes, not {time.minutes:g}"
        )
    if time.minutes > line:
        return bent(solve(bent, BEND_MAX, 1))
    return held(round(solve(held, max(time.from_soc, 1), 99), 1))


def scaled_curve(
    curve: Sequence[CurvePoint], old_max_kw: float, new_max_kw: float
) -> tuple[CurvePoint, ...]:
    """The same shape under another peak."""
    return tuple(CurvePoint(soc=p.soc, kw=round(p.kw * new_max_kw / old_max_kw, 1)) for p in curve)


def is_formula_curve(curve: Sequence[CurvePoint], dc_max_kw: float) -> bool:
    return any(
        len(curve) == len(shape)
        and all(
            p.soc == soc and abs(p.kw / dc_max_kw - share) < SHARE_TOLERANCE
            for p, (soc, share) in zip(curve, shape, strict=True)
        )
        for shape in FORMULA_SHAPES
    )
