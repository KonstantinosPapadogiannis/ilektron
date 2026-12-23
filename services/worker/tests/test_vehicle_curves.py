"""The curve sums behind ``config/vehicles_corrections.yaml`` (ADR 0023)."""

from __future__ import annotations

from itertools import pairwise

import pytest

from ilektron_worker.vehicle_curves import (
    ChargeTime,
    charge_minutes,
    fitted_curve,
    is_formula_curve,
    scaled_curve,
)
from ilektron_worker.vehicle_rows import CurvePoint, VehiclesError


def _curve(*points: tuple[float, float]) -> tuple[CurvePoint, ...]:
    return tuple(CurvePoint(soc=s, kw=k) for s, k in points)


def test_a_flat_curve_takes_energy_over_power() -> None:
    assert charge_minutes(_curve((0, 100), (100, 100)), 50, 10, 80) == pytest.approx(21.0)


def test_the_first_and_last_points_hold_outside_the_curve() -> None:
    assert charge_minutes(_curve((40, 100), (60, 100)), 50, 10, 80) == pytest.approx(21.0)


def test_power_is_interpolated_at_the_middle_of_each_percent() -> None:
    # 0-1 % at 10.5 kW and 1-2 % at 11.5 kW, 1 kWh each.
    curve = _curve((0, 10), (100, 110))
    assert charge_minutes(curve, 100, 0, 2) == pytest.approx(60 / 10.5 + 60 / 11.5)


def test_a_fitted_curve_takes_the_official_time() -> None:
    # Audi Q8 50 e-tron: 89 kWh, 150 kW, 10-80 % in about 28 minutes.
    time = ChargeTime(from_soc=10, to_soc=80, minutes=28)
    curve = fitted_curve(150, 89, time)
    assert [p.kw for p in curve] == [150, 150, 30]
    assert (curve[0].soc, curve[-1].soc) == (0, 100)
    assert charge_minutes(curve, 89, 10, 80) == pytest.approx(28, abs=0.1)


def test_a_time_shorter_than_the_peak_allows_is_an_error() -> None:
    with pytest.raises(VehiclesError, match=r"24\.9 minutes at the peak"):
        fitted_curve(150, 89, ChargeTime(from_soc=10, to_soc=80, minutes=20))


def test_a_short_peak_falls_in_a_bend_rather_than_a_line() -> None:
    # 200 kW and 70 kWh, 10-80 % in 30 minutes: 98 kW on average, half the peak.
    curve = fitted_curve(200, 70, ChargeTime(from_soc=10, to_soc=80, minutes=30))
    assert charge_minutes(curve, 70, 10, 80) == pytest.approx(30, abs=0.1)
    assert [(p.soc, p.kw) for p in curve[:2]] == [(0, 200), (10, 200)]
    assert (curve[-1].soc, curve[-1].kw) == (100, 40)
    kw = [p.kw for p in curve[1:]]
    drops = [a - b for a, b in pairwise(kw)]
    assert drops == sorted(drops, reverse=True) and min(drops) >= 0


def test_the_bend_and_the_line_meet() -> None:
    # 200 kW, 70 kWh: the peak held to 10 % and then a line gives 23.0 minutes.
    line, bend = (
        fitted_curve(200, 70, ChargeTime(from_soc=10, to_soc=80, minutes=m)) for m in (22.9, 23.1)
    )
    assert len(line) == 3 and len(bend) > 3
    assert all(
        charge_minutes(c, 70, 10, 80) == pytest.approx(m, abs=0.1)
        for c, m in ((line, 22.9), (bend, 23.1))
    )


def test_a_time_longer_than_the_shape_can_give_is_an_error() -> None:
    with pytest.raises(VehiclesError, match="at most"):
        fitted_curve(150, 89, ChargeTime(from_soc=10, to_soc=80, minutes=90))


def test_a_scaled_curve_keeps_the_shape() -> None:
    curve = _curve((0, 85), (50, 85), (100, 17))
    assert scaled_curve(curve, 85, 270) == _curve((0, 270), (50, 270), (100, 54))


@pytest.mark.parametrize(
    ("points", "peak", "expected"),
    [
        (((0, 100), (50, 100), (80, 60), (100, 30)), 100, True),
        (((0, 175), (50, 175), (80, 87.5), (100, 35)), 175, True),
        (((0, 111), (50, 111), (80, 67), (100, 33)), 111, True),  # rounded in the source
        (((0, 100), (50, 100), (80, 60), (100, 19)), 100, False),
        (((0, 100), (40, 100), (80, 60), (100, 30)), 100, False),
        (((0, 95), (75, 100), (100, 7)), 100, False),
        (((0, 100), (50, 100), (80, 60), (90, 40), (100, 30)), 100, False),
    ],
)
def test_the_two_formula_shapes_of_the_source(
    points: tuple[tuple[float, float], ...], peak: float, expected: bool
) -> None:
    assert is_formula_curve(_curve(*points), peak) is expected
