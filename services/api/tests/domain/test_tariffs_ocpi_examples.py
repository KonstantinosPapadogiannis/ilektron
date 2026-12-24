"""The worked examples of the OCPI specification, run through the M1 tariff engine.

Sources, quoted from OCPI 2.2.1 and its "release-2.2.1-bugfixes" text (2.3.0 says the
same unless a test notes otherwise):

- mod_tariffs, TariffDimensionType: ``TIME`` and ``PARKING_TIME`` are "defined in
  hours, step_size multiplier: 1 second"; ``ENERGY`` is "defined in kWh, step_size
  multiplier: 1 Wh". A ``TIME`` price is therefore per hour, never per minute.
- mod_tariffs, PriceComponent.step_size, and the tariff examples: the simple ones
  (tariff_1, tariff_2, tariff_13), the start fee and parking fee (tariff_9,
  tariff_10), and the minimum and maximum prices (tariff_12, tariff_6).
- mod_tariffs, "Example Tariff" for step_size (tariff_14), bugfixes text.
- mod_cdrs, "step_size": the time-of-use examples.

Prices are strings because the worker stores them that way: it parses the OCPI
``number`` into ``Decimal`` and dumps it to JSON as a string. Where the spec gives
minutes and no euro figure, the comment derives the euros from those minutes.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionEstimate, SessionInput

ATHENS = ZoneInfo("Europe/Athens")


def _tariff(elements: list[dict[str, Any]]) -> dict[str, Any]:
    return {"currency": "EUR", "type": "AD_HOC_PAYMENT", "elements": elements}


def _component(
    type_: str, price: str, vat: str | None = None, step_size: int | None = None
) -> dict[str, Any]:
    component: dict[str, Any] = {"type": type_, "price": price}
    if vat is not None:
        component["vat"] = vat
    if step_size is not None:
        component["step_size"] = step_size
    return component


def _element(
    *components: dict[str, Any], start_time: str | None = None, end_time: str | None = None
) -> dict[str, Any]:
    restrictions: dict[str, str] = {}
    if start_time is not None:
        restrictions["start_time"] = start_time
    if end_time is not None:
        restrictions["end_time"] = end_time
    return {"price_components": list(components), "restrictions": restrictions or None}


def _at(hour: int, minute: int) -> datetime:
    # A Monday in winter time, far from a DST change.
    return datetime(2026, 12, 28, hour, minute, tzinfo=ATHENS)


def _line(result: SessionEstimate, type_: str) -> Decimal:
    (amount,) = (c.amount for c in result.breakdown if c.type == type_)
    return amount


def _tariff_14() -> dict[str, Any]:
    """examples/tariff_14_step_size.json (the spec's JSON has no VAT)."""
    return _tariff(
        [
            _element(
                _component("TIME", "1.20", step_size=1800),
                _component("PARKING_TIME", "1.00", step_size=900),
                start_time="00:00",
                end_time="17:00",
            ),
            _element(
                _component("TIME", "2.40", step_size=900),
                _component("PARKING_TIME", "1.00", step_size=900),
                start_time="17:00",
                end_time="20:00",
            ),
            _element(
                _component("TIME", "2.40", step_size=900),
                start_time="20:00",
                end_time="00:00",
            ),
        ]
    )


def test_step_size_300_bills_6_minutes_of_time_as_10() -> None:
    # PriceComponent.step_size: "if type is TIME and step_size has a value of 300,
    # then time will be billed in blocks of 5 minutes. If 6 minutes were consumed,
    # 10 minutes (2 blocks of step_size) will be billed." At 1.20 EUR/h: 0.20 EUR.
    tariff = _tariff([_element(_component("TIME", "1.20", step_size=300))])
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("1"), minutes=6, start_at=_at(12, 0))
    )
    assert _line(result, "TIME") == Decimal("0.20")


def test_tariff_1_two_euro_per_hour_for_two_and_a_half_hours() -> None:
    # "For a charging session of 2.5 hours, this tariff will result in costs of
    # 5.00 euro (excl. VAT) or 5.50 euro (incl. VAT)."
    tariff = _tariff([_element(_component("TIME", "2.00", vat="10", step_size=60))])
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("20"), minutes=150, start_at=_at(12, 0))
    )
    assert result.net == Decimal("5.00")
    assert result.total == Decimal("5.50")


def test_tariff_2_one_ninety_per_hour_billed_in_5_minute_blocks() -> None:
    # "For a charging session of 2.5 hours, this tariff will result in costs of
    # 4.75 euro (excl. VAT) or 5.00 euro (incl. VAT)." (4.75 + 5.2 % = 4.997.)
    tariff = _tariff([_element(_component("TIME", "1.9", vat="5.2", step_size=300))])
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("20"), minutes=150, start_at=_at(12, 0))
    )
    assert result.net == Decimal("4.75")
    assert result.vat == Decimal("0.25")
    assert result.total == Decimal("5.00")


def _energy_tariff(
    *,
    start_fee: bool = False,
    min_price: dict[str, str] | None = None,
    max_price: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The spec's EUR 0.25 per kWh examples: 10 % VAT, billed per 1 Wh, and a start fee
    of EUR 0.50 at 20 % VAT when asked for."""
    components = [_component("ENERGY", "0.25", vat="10", step_size=1)]
    if start_fee:
        components.insert(0, _component("FLAT", "0.50", vat="20"))
    tariff = _tariff([_element(*components)])
    if min_price is not None:
        tariff["min_price"] = min_price
    if max_price is not None:
        tariff["max_price"] = max_price
    return tariff


def test_simple_tariff_twenty_five_cents_per_kwh() -> None:
    # "This tariff will result in costs of EUR 5.00 (excl. VAT) or EUR 5.50 (incl.
    # VAT) when 20 kWh are charged."
    result = estimate_session_cost(
        _energy_tariff(), SessionInput(kwh=Decimal("20"), minutes=60, start_at=_at(12, 0))
    )
    assert result.net == Decimal("5.00")
    assert result.total == Decimal("5.50")


def test_tariff_9_start_fee_and_energy() -> None:
    # "This tariff will result in total cost of EUR 5.50 (excl. VAT) or EUR 6.10
    # (incl. VAT) when 20 kWh are charged."
    result = estimate_session_cost(
        _energy_tariff(start_fee=True),
        SessionInput(kwh=Decimal("20"), minutes=60, start_at=_at(12, 0)),
    )
    assert result.net == Decimal("5.50")
    assert result.total == Decimal("6.10")


@pytest.mark.parametrize(
    ("kwh", "net", "total", "capped"),
    [("20", "5.00", "5.50", False), ("1.5", "0.50", "0.55", True)],
)
def test_tariff_12_minimum_price(kwh: str, net: str, total: str, capped: bool) -> None:
    # Minimum price EUR 0.50 (excl. VAT), EUR 0.55 (incl. VAT): "costs of EUR 5.00
    # (excl. VAT) or EUR 5.50 (incl. VAT) when 20 kWh are charged. But if less than
    # 2 kWh is charged, EUR 0.50 (excl. VAT) or EUR 0.55 (incl. VAT) will be billed."
    tariff = _energy_tariff(min_price={"excl_vat": "0.50", "incl_vat": "0.55"})
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal(kwh), minutes=60, start_at=_at(12, 0))
    )
    assert result.net == Decimal(net)
    assert result.total == Decimal(total)
    assert result.price_capped is capped


@pytest.mark.parametrize(
    ("kwh", "net", "total", "capped"),
    [("50", "10.00", "11.00", True), ("30", "8.00", "8.85", False)],
)
def test_tariff_6_maximum_price(kwh: str, net: str, total: str, capped: bool) -> None:
    # Maximum price EUR 10 (excl. VAT), EUR 11 (incl. VAT), with the start fee: "For a
    # charging session where 50 kWh are charged, this tariff will result in costs of
    # EUR 10.00 (excl. VAT) or EUR 11.00 (incl. VAT) due to the price limit. If only
    # 30 kWh were charged, the costs would be EUR 8.00 (excl. VAT) and EUR 8.85 (incl.
    # VAT)."
    tariff = _energy_tariff(start_fee=True, max_price={"excl_vat": "10.00", "incl_vat": "11.00"})
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal(kwh), minutes=60, start_at=_at(12, 0))
    )
    assert result.net == Decimal(net)
    assert result.total == Decimal(total)
    assert result.price_capped is capped


def test_tariff_13_charging_and_parking_time_per_hour() -> None:
    # "150 minutes (charging) + 42 minutes (parking) ... total cost of 11.25 euro
    # (excl. VAT) or 12.75 euro (incl. VAT). Because the parking time is billed per
    # 5 minutes, the driver has to pay for 45 minutes of parking."
    tariff = _tariff(
        [
            _element(
                _component("TIME", "3.00", vat="10", step_size=60),
                _component("PARKING_TIME", "5.00", vat="20", step_size=300),
            )
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("20"), minutes=150, start_at=_at(12, 0), parking_minutes=42),
    )
    assert _line(result, "TIME") == Decimal("7.50")
    assert _line(result, "PARKING_TIME") == Decimal("3.75")
    assert result.net == Decimal("11.25")
    assert result.total == Decimal("12.75")


def test_tariff_10_start_fee_energy_and_parking_per_hour() -> None:
    # "20 kWh are charged and the vehicle is parked for 40 minutes after the session
    # ended ... 7.00 euro (excl. VAT) or 7.90 euro (incl. VAT)", parking billed as
    # 45 minutes. The spec gives no charging time; with no TIME component it cannot
    # change the price, so any positive value will do.
    tariff = _tariff(
        [
            _element(
                _component("FLAT", "0.50", vat="20", step_size=1),
                _component("ENERGY", "0.25", vat="10", step_size=1),
                _component("PARKING_TIME", "2.00", vat="20", step_size=900),
            )
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("20"), minutes=60, start_at=_at(12, 0), parking_minutes=40),
    )
    assert _line(result, "PARKING_TIME") == Decimal("1.50")
    assert result.net == Decimal("7.00")
    assert result.total == Decimal("7.90")


def test_tariff_14_example_2_rounds_the_charging_total_with_the_last_step() -> None:
    # "plugs in at 16:35 and charges for 35 minutes ... the total charging time is
    # rounded up from 35 to 45 minutes ... 25 minutes ... 1.20 per hour 0.50,
    # 20 minutes ... 2.40 per hour 0.80, Total 1.30."
    result = estimate_session_cost(
        _tariff_14(), SessionInput(kwh=Decimal("5"), minutes=35, start_at=_at(16, 35))
    )
    assert _line(result, "TIME") == Decimal("1.30")
    assert result.total == Decimal("1.30")


def test_cdr_time_of_use_rounds_the_time_total_once() -> None:
    # mod_cdrs step_size: "Time costs EUR 5 per hour before 17:00 and EUR 7 per hour
    # after 17:00. Both Price Components have a step_size of 10 minutes. If a driver
    # charges 6 minutes before 17:00 and 22 minutes after 17:00 ... rounds this up to
    # 30 minutes total, so 24 minutes after 17:00 will be billed." Derived euros:
    # 6/60 x 5 + 24/60 x 7 = 0.50 + 2.80 = 3.30 (not 36 minutes and 4.00).
    tariff = _tariff(
        [
            _element(_component("TIME", "5", step_size=600), start_time="00:00", end_time="17:00"),
            _element(_component("TIME", "7", step_size=600), start_time="17:00", end_time="00:00"),
        ]
    )
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("5"), minutes=28, start_at=_at(16, 54))
    )
    assert _line(result, "TIME") == Decimal("3.30")


def test_cdr_energy_time_of_use_rounds_the_energy_total_once() -> None:
    # mod_cdrs step_size: "Energy costs EUR 0.20 per kWh before 17:00 and EUR 0.27 per
    # kWh after 17:00. Both Price Components have a step_size of 500 Wh. If a driver
    # charges 4.3 kWh before 17:00 and 1.1 kWh after 17:00 ... rounds this up to
    # 5.5 kWh total. It does NOT round the energy used after 17:00 to 1.5 kWh."
    # 5.4 kWh over 54 minutes, 43 of them before 17:00, puts 4.3 kWh before and
    # 1.1 kWh after. Derived euros: 4.3 x 0.20 + 1.2 x 0.27 = 1.184 (not 1.265).
    tariff = _tariff(
        [
            _element(
                _component("ENERGY", "0.20", step_size=500), start_time="00:00", end_time="17:00"
            ),
            _element(
                _component("ENERGY", "0.27", step_size=500), start_time="17:00", end_time="00:00"
            ),
        ]
    )
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("5.4"), minutes=54, start_at=_at(16, 17))
    )
    assert result.total == Decimal("1.18")


def test_cdr_charging_time_is_not_rounded_when_parking_follows() -> None:
    # mod_cdrs step_size: "step_size for both charging (TIME) and parking is 5 minutes.
    # After 21 minutes of charging, the EV is full but remains connected for 7 more
    # minutes. The cost of charging will be calculated based on 21 minutes (not 25).
    # The cost of parking will be calculated based on 10 minutes." The spec gives no
    # prices; at 1.20 EUR/h for both: 0.42 (not 0.50) and 0.20.
    tariff = _tariff(
        [
            _element(
                _component("TIME", "1.20", step_size=300),
                _component("PARKING_TIME", "1.20", step_size=300),
            )
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("5"), minutes=21, start_at=_at(12, 0), parking_minutes=7),
    )
    assert _line(result, "TIME") == Decimal("0.42")
    assert _line(result, "PARKING_TIME") == Decimal("0.20")


def test_cdr_step_rounds_only_the_parking_total_when_both_are_used() -> None:
    # mod_cdrs step_size: "Time spent charging costs EUR 1.00 per hour and time spent
    # parking (not charging) costs EUR 2.00 per hour. Both Price Components have a
    # step_size of 10 minutes. If a driver charges 21 minutes, and keeps his EV
    # connected while it is full for another 16 minutes, then the step_size rounds the
    # parking duration up to 20 minutes ... Note that the charging duration is not
    # rounded up." Derived euros: 21/60 x 1.00 + 20/60 x 2.00 = 0.35 + 0.666... = 1.02.
    tariff = _tariff(
        [
            _element(
                _component("TIME", "1.00", step_size=600),
                _component("PARKING_TIME", "2.00", step_size=600),
            )
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("5"), minutes=21, start_at=_at(12, 0), parking_minutes=16),
    )
    assert _line(result, "TIME") == Decimal("0.35")
    assert _line(result, "PARKING_TIME") == Decimal("0.67")
    assert result.net == Decimal("1.02")
    assert result.total == Decimal("1.02")


def test_charging_time_keeps_its_step_when_parking_is_not_priced() -> None:
    # tariff_1 has only a TIME component: "the driver will not be billed for time they
    # are not charging". With no PARKING_TIME period to take the session's one step,
    # the step still rounds the charging total: 21 minutes at step 300 bill 25.
    tariff = _tariff([_element(_component("TIME", "1.20", step_size=300))])
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("5"), minutes=21, start_at=_at(12, 0), parking_minutes=7),
    )
    assert _line(result, "TIME") == Decimal("0.50")
    assert [c.type for c in result.breakdown] == ["TIME"]


def test_tariff_14_example_1_rounds_the_parking_and_not_the_charging() -> None:
    # bugfixes text: "plugs in at 16:55 and charges for 10 minutes ... stay plugged in
    # for 2 more minutes ... The parking time of 2 minutes is rounded to 15 minutes
    # according to the step size of the last parking time period. As a result, the
    # session costs EUR 0.55": 5 minutes at 1.20/h, 0.10, and 5 at 2.40/h, 0.20, of
    # charging; 15 minutes at 1.00/h, 0.25, of parking. (The original 2.2.1 text
    # rounded the whole 12 minutes instead and printed 0.383.)
    result = estimate_session_cost(
        _tariff_14(),
        SessionInput(kwh=Decimal("2"), minutes=10, start_at=_at(16, 55), parking_minutes=2),
    )
    assert _line(result, "TIME") == Decimal("0.30")
    assert _line(result, "PARKING_TIME") == Decimal("0.25")
    assert result.total == Decimal("0.55")


def test_tariff_14_parking_that_turns_free_at_20_00() -> None:
    # bugfixes text, "switching to Free-of-Charge Tariff Element": "plugs in at 19:40
    # and charges for 12 minutes ... stay plugged in for 20 more minutes ... The total
    # of billable parking time for the session is 8 minutes. This is rounded up to 15
    # minutes ... The extra 7 minutes are then added to ... the one from 19:52 to
    # 20:00. So the user is billed EUR 0.25 for 15 minutes of parking and that makes a
    # total session fee of EUR 0.73", with 12 minutes of charging at 2.40/h, 0.48.
    # (The original 2.2.1 text printed 0.78; 2.3.0 prints a table that does not add up.)
    result = estimate_session_cost(
        _tariff_14(),
        SessionInput(kwh=Decimal("3"), minutes=12, start_at=_at(19, 40), parking_minutes=20),
    )
    assert _line(result, "TIME") == Decimal("0.48")
    assert _line(result, "PARKING_TIME") == Decimal("0.25")
    assert result.total == Decimal("0.73")


def test_parking_is_priced_from_the_moment_charging_ends() -> None:
    # Not a spec example: parking is free until 18:00 and 6.00 EUR/h after it.
    # Charging 17:30-18:00, then parked 18:00-18:30: 3.00 EUR. Priced from the plug-in
    # time instead, the parking would fall in the free half hour.
    tariff = _tariff(
        [
            _element(
                _component("PARKING_TIME", "0", step_size=60), start_time="00:00", end_time="18:00"
            ),
            _element(
                _component("PARKING_TIME", "6.00", step_size=60),
                start_time="18:00",
                end_time="00:00",
            ),
        ]
    )
    result = estimate_session_cost(
        tariff,
        SessionInput(kwh=Decimal("5"), minutes=30, start_at=_at(17, 30), parking_minutes=30),
    )
    assert _line(result, "PARKING_TIME") == Decimal("3.00")


def test_live_tariff_8_charges_time_per_hour() -> None:
    # Not a spec example: tariff 8 of the live registry as ingested on 2026-12-24,
    # the one that showed the unit bug (a 60-minute session came out at 153.65 EUR).
    # FLAT 1.0100 + 60 minutes at 2.5440 EUR/h = 3.554, no VAT declared; in cents,
    # TIME 2.54 and FLAT 1.01 (ADR 0030).
    tariff = _tariff(
        [
            _element(
                _component("FLAT", "1.0100", step_size=1),
                _component("TIME", "2.5440", step_size=1),
            )
        ]
    )
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("10"), minutes=60, start_at=_at(12, 0))
    )
    assert _line(result, "TIME") == Decimal("2.54")
    assert result.net == Decimal("3.55")
    assert result.total == Decimal("3.55")
    assert result.vat_declared is False
