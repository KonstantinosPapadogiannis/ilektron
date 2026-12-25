"""The 8 golden cases from the plan (features.md §M1 / plan §Φ2)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionInput

ATHENS = ZoneInfo("Europe/Athens")


def _tariff(
    elements: list[dict],
    currency: str = "EUR",
    type_: str = "AD_HOC_PAYMENT",
    min_price: dict | None = None,
    max_price: dict | None = None,
) -> dict:
    tariff = {"currency": currency, "type": type_, "elements": elements}
    if min_price is not None:
        tariff["min_price"] = min_price
    if max_price is not None:
        tariff["max_price"] = max_price
    return tariff


def _energy_element(price: str, vat: str | None, step_size: int | None = None, **restrictions):
    component: dict = {"type": "ENERGY", "price": price}
    if vat is not None:
        component["vat"] = vat
    if step_size is not None:
        component["step_size"] = step_size
    return {"price_components": [component], "restrictions": restrictions or None}


def test_flat_rate_30kwh_with_6pct_vat() -> None:
    tariff = _tariff([_energy_element("0.45", "6")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.total == Decimal("14.31")


def test_step_size_rounds_energy_up_to_the_wh_step() -> None:
    tariff = _tariff([_energy_element("0.45", "6", step_size=1000)])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30.2"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.total == Decimal("14.79")


def test_time_of_use_splits_the_session_at_the_tariff_change() -> None:
    tariff = _tariff(
        [
            _energy_element("0.40", "6", start_time="07:00", end_time="23:00"),
            _energy_element("0.30", "6", start_time="23:00", end_time="07:00"),
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("20"),
            minutes=60,
            start_at=datetime(2026, 12, 17, 22, 30, tzinfo=ATHENS),
            power_kw=Decimal("20"),
        ),
    )
    assert result.net == Decimal("7.00")
    assert result.total == Decimal("7.42")


def test_time_of_use_reads_the_wall_clock_of_a_fixed_offset_start() -> None:
    """The API's ``start_at`` arrives with a fixed offset (pydantic's ``+02:00``), not a
    named zone; its time of day still compares with the elements' local times."""
    tariff = _tariff(
        [
            _energy_element("0.40", "6", start_time="07:00", end_time="23:00"),
            _energy_element("0.30", "6", start_time="23:00", end_time="07:00"),
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("20"),
            minutes=60,
            start_at=datetime(2026, 12, 17, 22, 30, tzinfo=timezone(timedelta(hours=2))),
        ),
    )
    assert result.total == Decimal("7.42")


def test_a_night_flat_fee_applies_at_a_fixed_offset_start() -> None:
    tariff = _tariff(
        [
            {
                "price_components": [{"type": "FLAT", "price": "1.00", "vat": "6"}],
                "restrictions": {"start_time": "23:00", "end_time": "07:00"},
            },
            _energy_element("0.40", "6"),
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("10"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 23, 30, tzinfo=timezone(timedelta(hours=2))),
        ),
    )
    assert result.net == Decimal("5.00")
    assert result.total == Decimal("5.30")


def test_empty_vat_gives_net_amount_and_not_declared_flag() -> None:
    tariff = _tariff([_energy_element("0.45", None)])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.vat_declared is False
    assert result.total == result.net
    assert result.net == Decimal("13.50")


def test_vat_6_point_0_matches_vat_6() -> None:
    tariff = _tariff([_energy_element("0.45", "6.0")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.total == Decimal("14.31")


def test_parking_time_24pct_vat_raises_no_quality_flag() -> None:
    tariff = _tariff(
        [{"price_components": [{"type": "PARKING_TIME", "price": "0.01", "vat": "24"}]}]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("0"),
            minutes=10,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.high_vat_energy_flag is False


def test_energy_24pct_vat_raises_a_quality_flag() -> None:
    tariff = _tariff([_energy_element("0.45", "24")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert result.high_vat_energy_flag is True


def test_end_time_midnight_means_end_of_day_not_zero_minutes() -> None:
    tariff = _tariff([_energy_element("0.40", "6", start_time="20:00", end_time="00:00")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("10"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 23, 0, tzinfo=ATHENS),
        ),
    )
    assert result.net == Decimal("4.00")


@pytest.mark.parametrize("kwh", [Decimal("0.1"), Decimal("10"), Decimal("50")])
def test_total_is_monotonic_in_energy(kwh: Decimal) -> None:
    tariff = _tariff([_energy_element("0.45", "6")])
    lower = estimate_session_cost(
        tariff,
        SessionInput(kwh=kwh, minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)),
    )
    higher = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=kwh + Decimal("1"),
            minutes=30,
            start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS),
        ),
    )
    assert higher.total >= lower.total


def test_total_never_negative() -> None:
    tariff = _tariff([_energy_element("0.45", "6")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("0"), minutes=0, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert result.total >= Decimal("0")


def test_min_price_excl_vat_raises_a_small_session_to_the_floor() -> None:
    tariff = _tariff([_energy_element("0.45", "6")], min_price={"excl_vat": "5.00"})
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("2"), minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert result.net == Decimal("5.00")
    assert result.total == Decimal("5.30")
    assert sum((c.amount for c in result.breakdown), Decimal("0")) == result.net


def test_min_price_excl_vat_with_a_zero_raw_net_adds_a_cap_line() -> None:
    tariff = _tariff([_energy_element("0.45", "6")], min_price={"excl_vat": "5.00"})
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("0"), minutes=0, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert result.net == Decimal("5.00")
    assert result.total == Decimal("5.00")
    cap_lines = [c for c in result.breakdown if c.type == "CAP"]
    assert len(cap_lines) == 1
    assert cap_lines[0].vat_rate is None
    assert sum((c.amount for c in result.breakdown), Decimal("0")) == result.net


def test_min_price_leaves_a_session_already_above_the_floor_untouched() -> None:
    tariff = _tariff([_energy_element("0.45", "6")], min_price={"excl_vat": "5.00"})
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"), minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert result.net == Decimal("13.50")
    assert result.total == Decimal("14.31")


def test_max_price_excl_vat_caps_a_large_session_and_scales_the_breakdown() -> None:
    tariff = _tariff(
        [
            {"price_components": [{"type": "FLAT", "price": "1.00", "vat": "6"}]},
            _energy_element("0.45", "6"),
        ],
        max_price={"excl_vat": "10.00"},
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"), minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert result.net == Decimal("10.00")
    assert result.total == Decimal("10.60")
    assert sum((c.amount for c in result.breakdown), Decimal("0")) == result.net


def test_min_price_incl_vat_binds_independently_of_the_excl_vat_floor() -> None:
    tariff = _tariff([_energy_element("0.45", "6")], min_price={"incl_vat": "6.00"})
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("2"), minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    # 2 kWh at 0.45 nets 0.90 EUR; no excl_vat floor applies, but the incl_vat
    # floor still raises the VAT-inclusive total to 6.00.
    assert result.total == Decimal("6.00")


def test_total_equals_sum_of_component_breakdowns() -> None:
    tariff = _tariff([_energy_element("0.45", "6")])
    result = estimate_session_cost(
        tariff,
        SessionInput(
            kwh=Decimal("30"), minutes=30, start_at=datetime(2026, 12, 17, 18, 0, tzinfo=ATHENS)
        ),
    )
    assert sum((p.amount for p in result.breakdown), Decimal("0")) == result.net
