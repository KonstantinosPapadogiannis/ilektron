"""The worked examples of the OCPI specification, run through the M1 tariff engine.

Sources, quoted from OCPI 2.2.1 and its "release-2.2.1-bugfixes" text (2.3.0 says the
same unless a test notes otherwise):

- mod_tariffs, TariffDimensionType: ``TIME`` and ``PARKING_TIME`` are "defined in
  hours, step_size multiplier: 1 second"; ``ENERGY`` is "defined in kWh, step_size
  multiplier: 1 Wh". A ``TIME`` price is therefore per hour, never per minute.
- mod_tariffs, PriceComponent.step_size, and the simple tariff examples
  (tariff_1, tariff_2, tariff_10, tariff_13).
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
    assert result.total == Decimal("5.00")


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


def test_live_tariff_8_charges_time_per_hour() -> None:
    # Not a spec example: tariff 8 of the live registry as ingested on 2026-12-24,
    # the one that showed the unit bug (a 60-minute session came out at 153.65 EUR).
    # FLAT 1.0100 + 60 minutes at 2.5440 EUR/h = 3.554, no VAT declared.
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
    assert _line(result, "TIME") == Decimal("2.544")
    assert result.total == Decimal("3.55")
    assert result.vat_declared is False
