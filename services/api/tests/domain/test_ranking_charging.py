"""Charging power, time and energy for M2 (features.md §M2: ``min(curve, socket, OBC)``,
losses as an explicit assumption; ADR 0026).

Nothing here assumes a power the data does not give: an AC plan needs the on-board
charger and its phases, a DC plan needs the charging curve.
"""

from __future__ import annotations

import pytest

from ilektron_api.domain.ranking.charging import (
    Connector,
    LossBand,
    Losses,
    Vehicle,
    charge,
    current_for,
    plan_reasons,
)

# The shape of config/ranking.yaml's losses (ADAC, 06.08.2026).
LOSSES = Losses(
    ac=(LossBand(0, 0.242), LossBand(4.1, 0.128), LossBand(11, 0.070)),
    dc=0.10,
)


def _car(**overrides: object) -> Vehicle:
    fields: dict[str, object] = {
        "usable_kwh": 60.0,
        "obc_kw": 11.0,
        "ac_phases": 3,
        "ac_ports": ("type2",),
        "dc_ports": ("ccs",),
        "dc_max_kw": 100.0,
        "dc_curve": ((0.0, 100.0), (100.0, 100.0)),
    }
    fields.update(overrides)
    return Vehicle(**fields)  # type: ignore[arg-type]


AC22 = Connector(standard="IEC_62196_T2", power_type="AC_3_PHASE", kw=22.0)
AC_1P_74 = Connector(standard="IEC_62196_T2", power_type="AC_1_PHASE", kw=7.4)
DC150 = Connector(standard="IEC_62196_T2_COMBO", power_type="DC", kw=150.0)
DC50 = Connector(standard="IEC_62196_T2_COMBO", power_type="DC", kw=50.0)
CHADEMO50 = Connector(standard="CHADEMO", power_type="DC", kw=50.0)


@pytest.mark.parametrize(
    ("kw", "fraction"),
    [
        (1.8, 0.242),
        (2.3, 0.242),
        (3.7, 0.242),
        (4.1, 0.128),
        (7.4, 0.128),
        (10.99, 0.128),
        (11, 0.070),
        (22, 0.070),
    ],
)
def test_the_ac_loss_is_the_one_measured_at_the_highest_power_at_or_below(
    kw: float, fraction: float
) -> None:
    assert LOSSES.ac_fraction(kw) == fraction


def test_ac_at_the_on_board_charger_with_its_loss() -> None:
    # 20 -> 80 % of 60 kWh is 36 kWh in the battery; 11 kW at the plug, 7 % lost.
    c = charge(_car(), AC22, 20, 80, LOSSES)
    assert c is not None
    assert c.current == "AC"
    assert c.kw == pytest.approx(11.0)
    assert c.loss == 0.070
    assert c.kwh_stored == pytest.approx(36.0)
    assert c.kwh_billed == pytest.approx(36.0 / 0.93)
    assert c.minutes == pytest.approx(36.0 / 0.93 / 11.0 * 60)


def test_a_one_phase_car_on_a_three_phase_point_gets_one_phase() -> None:
    # 22 kW over three phases is 7.33 kW a phase; the car takes 7.4 kW on its one.
    c = charge(_car(obc_kw=7.4, ac_phases=1), AC22, 20, 80, LOSSES)
    assert c is not None
    assert c.kw == pytest.approx(22.0 / 3)
    assert c.loss == 0.128


def test_a_three_phase_car_on_a_one_phase_point_gets_a_third_of_its_charger() -> None:
    c = charge(_car(), AC_1P_74, 20, 80, LOSSES)
    assert c is not None
    assert c.kw == pytest.approx(11.0 / 3)
    assert c.loss == 0.242


def test_a_two_phase_car_uses_two_phases() -> None:
    c = charge(_car(obc_kw=7.2, ac_phases=2), AC22, 20, 80, LOSSES)
    assert c is not None
    assert c.kw == pytest.approx(7.2)


def test_dc_follows_the_curve_and_its_flat_ends() -> None:
    # Below the curve's first point the first power holds, above its last the last.
    curve = ((10.0, 80.0), (50.0, 80.0), (80.0, 40.0))
    car = _car(dc_curve=curve, dc_max_kw=80.0)
    c = charge(car, DC150, 48, 52, LOSSES)
    assert c is not None
    # Steps of 1 %: midpoints 48.5, 49.5 at 80 kW, 50.5 and 51.5 on the slope.
    powers = [80.0, 80.0, 80 - 40 * 0.5 / 30, 80 - 40 * 1.5 / 30]
    expected = sum(0.6 / (p * 0.9) * 60 for p in powers)
    assert c.current == "DC"
    assert c.minutes == pytest.approx(expected)
    assert c.kwh_billed == pytest.approx(2.4 / 0.9)
    assert c.loss == 0.10
    low = charge(car, DC150, 0, 2, LOSSES)
    high = charge(car, DC150, 95, 100, LOSSES)
    assert low is not None and high is not None
    assert low.minutes == pytest.approx(2 * 0.6 / (80 * 0.9) * 60)
    assert high.minutes == pytest.approx(5 * 0.6 / (40 * 0.9) * 60)


def test_dc_is_capped_by_the_connector_and_by_the_cars_maximum() -> None:
    c = charge(_car(), DC50, 20, 80, LOSSES)
    assert c is not None
    assert c.kw == pytest.approx(50.0)  # the average power at the plug
    capped = charge(_car(dc_max_kw=60.0), DC150, 20, 80, LOSSES)
    assert capped is not None
    assert capped.kw == pytest.approx(60.0)


def test_the_power_shown_for_dc_is_the_sessions_average_at_the_plug() -> None:
    curve = ((0.0, 100.0), (50.0, 100.0), (100.0, 50.0))
    c = charge(_car(dc_curve=curve), DC150, 0, 100, LOSSES)
    assert c is not None
    assert c.kw == pytest.approx(c.kwh_billed / (c.minutes / 60))
    assert 50.0 < c.kw < 100.0


def test_no_ac_plan_without_the_on_board_charger_or_its_phases() -> None:
    assert plan_reasons(_car(obc_kw=None)) == {"AC": "no_obc", "DC": None}
    assert plan_reasons(_car(ac_phases=None)) == {"AC": "no_phases", "DC": None}
    assert plan_reasons(_car(ac_ports=())) == {"AC": "no_port", "DC": None}
    assert charge(_car(obc_kw=None), AC22, 20, 80, LOSSES) is None
    assert charge(_car(ac_phases=None), AC22, 20, 80, LOSSES) is None


def test_no_dc_plan_without_a_curve_even_with_a_maximum_power() -> None:
    no_curve = _car(dc_curve=None, dc_max_kw=100.0)
    assert plan_reasons(no_curve) == {"AC": None, "DC": "no_curve"}
    assert charge(no_curve, DC150, 20, 80, LOSSES) is None
    assert plan_reasons(_car(dc_curve=())) == {"AC": None, "DC": "no_curve"}
    ac_only = _car(dc_ports=(), dc_curve=None, dc_max_kw=None)
    assert plan_reasons(ac_only) == {"AC": None, "DC": "no_port"}


def test_a_tesla_supercharger_port_alone_maps_to_no_registry_socket() -> None:
    car = _car(dc_ports=("tesla_suc",))
    assert plan_reasons(car) == {"AC": None, "DC": "no_port"}
    assert current_for(car, DC150) is None


@pytest.mark.parametrize(
    ("ports", "connector", "current"),
    [
        (("ccs",), DC150, "DC"),
        (("tesla_ccs",), DC150, "DC"),
        (("chademo",), CHADEMO50, "DC"),
        (("ccs",), CHADEMO50, None),
        (("chademo",), DC150, None),
    ],
)
def test_dc_ports_match_their_registry_socket(
    ports: tuple[str, ...], connector: Connector, current: str | None
) -> None:
    assert current_for(_car(dc_ports=ports), connector) == current


@pytest.mark.parametrize(
    "connector",
    [
        Connector(standard="IEC_62196_T2", power_type="DC", kw=47.0),  # a socket, not DC
        Connector(standard="DOMESTIC_F", power_type="AC_1_PHASE", kw=2.3),
        Connector(standard="IEC_62196_T2", power_type="AC_3_PHASE", kw=None),
        Connector(standard="IEC_62196_T2", power_type="AC_3_PHASE", kw=0.0),
        Connector(standard="IEC_62196_T2_COMBO", power_type="DC", kw=0.1),
    ],
)
def test_connectors_that_cannot_be_planned(connector: Connector) -> None:
    assert current_for(_car(), connector) is None
    assert charge(_car(), connector, 20, 80, LOSSES) is None


def test_a_type1_car_needs_a_type1_socket() -> None:
    car = _car(ac_ports=("type1",))
    assert current_for(car, AC22) is None
    t1 = Connector(standard="IEC_62196_T1", power_type="AC_1_PHASE", kw=7.4)
    assert current_for(car, t1) == "AC"


def test_the_window_must_go_up() -> None:
    with pytest.raises(ValueError, match="soc_to"):
        charge(_car(), AC22, 80, 80, LOSSES)
