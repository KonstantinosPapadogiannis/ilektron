# ruff: noqa: RUF003 -- the formula and Greek text, not Latin letters.
"""M3, the EV fit of a route (features.md §M3, ADR 0028): the energy arithmetic and the
route's land part, before the ferry."""

from __future__ import annotations

from decimal import Decimal

import pytest

from ilektron_api.domain.fit.energy import fit
from ilektron_api.domain.fit.route import Step, cut, land


def test_golden_fits_without_a_stop() -> None:
    # features.md §M3: 77 kWh, 17 kWh/100 km, 250 km, margin 15 %, 90 % down to 10 %.
    f = fit(km=Decimal(250), usable_kwh=77, consumption_kwh_100km=17, soc_from=90, soc_min=10,
            margin_pct=15)  # fmt: skip
    assert f.needed_kwh == Decimal("48.875")
    assert f.available_kwh == Decimal("61.6")
    assert f.fits
    assert f.shortfall_kwh == 0
    assert f.arrival_soc == Decimal("26.5")  # (61.6 - 48.875) / 77 + 10 %, rounded down


def test_short_of_energy_gives_the_reach() -> None:
    f = fit(km=Decimal(500), usable_kwh=77, consumption_kwh_100km=17, soc_from=90, soc_min=10,
            margin_pct=15)  # fmt: skip
    assert f.needed_kwh == Decimal("97.75")
    assert not f.fits
    assert f.shortfall_kwh == Decimal("36.15")
    assert f.arrival_soc is None
    # 61.6 kWh at 17 × 1.15 = 19.55 kWh/100 km: 315.089... km, rounded down to the metre.
    assert f.reach_km == Decimal("315.089")


def test_starting_at_the_floor_reaches_nothing() -> None:
    f = fit(km=Decimal(10), usable_kwh=60, consumption_kwh_100km=16, soc_from=10, soc_min=10,
            margin_pct=15)  # fmt: skip
    assert f.available_kwh == 0 and not f.fits and f.reach_km == 0


def test_energies_are_plain_decimals_to_the_wh() -> None:
    # 75 kWh from 90 % to 10 % is 60 kWh: never 6E+1. 499.785 km of road gives floats'
    # tails, rounded up to the Wh for what is needed.
    f = fit(km=Decimal("499.7853"), usable_kwh=75, consumption_kwh_100km=16.7, soc_from=90,
            soc_min=10, margin_pct=15)  # fmt: skip
    assert str(f.available_kwh) == "60"
    assert str(f.needed_kwh) == "95.984"  # 95.98396... up
    assert str(f.shortfall_kwh) == "35.984"


def _step(mode: str, metres: float, coords: list[tuple[float, float]], name: str = "") -> Step:
    return Step(mode=mode, metres=metres, seconds=metres / 20, coordinates=tuple(coords),
                name=name)  # fmt: skip


def test_land_stops_at_the_first_ferry() -> None:
    steps = [
        _step("driving", 1000, [(23.64, 37.94), (23.637, 37.948)]),
        _step("ferry", 328000, [(23.637, 37.948), (25.14, 35.34)], "Πειραιάς - Ηράκλειο"),
        _step("driving", 2000, [(25.14, 35.34), (25.144, 35.338)]),
    ]
    part = land(steps)
    assert part.metres == 1000 and part.seconds == 50
    assert part.coordinates == ((23.64, 37.94), (23.637, 37.948))
    assert part.ferry is not None
    assert part.ferry.name == "Πειραιάς - Ηράκλειο"
    assert part.ferry.port == (23.637, 37.948)
    assert part.ferry.metres == 328000


def test_land_without_a_ferry_is_the_whole_route() -> None:
    steps = [
        _step("driving", 1000, [(0, 0), (0, 0.01)]),
        _step("driving", 500, [(0, 0.01), (0, 0.02)]),
    ]
    part = land(steps)
    assert part.metres == 1500 and part.ferry is None
    assert part.coordinates == ((0, 0), (0, 0.01), (0, 0.02))


def test_cut_keeps_the_first_share_of_the_line() -> None:
    line = ((0.0, 0.0), (0.0, 1.0), (0.0, 2.0))
    assert cut(line, 0.25) == ((0.0, 0.0), (0.0, 0.5))
    assert cut(line, 1) == line
    assert cut(line, 0.75) == ((0.0, 0.0), (0.0, 1.0), (0.0, 1.5))
    with pytest.raises(ValueError):
        cut(line, 0)
