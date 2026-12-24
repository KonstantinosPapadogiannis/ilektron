"""How the M1 tariff engine rounds money (ADR 0030).

OCPI leaves rounding to the parties: "price rounding has to be done according to rules
and restrictions set by applicable laws, contracts between the parties using OCPI and
the currency used" (mod_tariffs, the NOTE after the Tariff object). The engine works
out every amount exactly and rounds only what it returns, to the cent, half up:

- ``net`` is the exact net, rounded;
- ``total`` is the exact net plus the exact VAT, rounded once, then held to any
  ``incl_vat`` cap (ADR 0014);
- ``vat`` is that total before an ``incl_vat`` cap, minus ``net``;
- the breakdown's lines are cents that add up to ``net``: each line is floored to the
  cent, and the cents still missing go to the lines with the largest remainders, the
  earlier line first on a tie.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from itertools import product
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionEstimate, SessionInput

ATHENS = ZoneInfo("Europe/Athens")


def _tariff(elements: list[dict[str, Any]], **limits: dict[str, str]) -> dict[str, Any]:
    return {"currency": "EUR", "type": "AD_HOC_PAYMENT", "elements": elements, **limits}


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


def _lines(result: SessionEstimate) -> dict[str, Decimal]:
    return {c.type: c.amount for c in result.breakdown}


def _amounts(result: SessionEstimate) -> list[Decimal]:
    return [result.net, result.vat, result.total, *(c.amount for c in result.breakdown)]


def _live_tariff_1() -> dict[str, Any]:
    """Tariff 1 of the live registry (DEI Blue), as ingested on 2026-12-24."""
    return _tariff([_element(_component("ENERGY", "0.4245", vat="6", step_size=1))])


def _live_tariff_8() -> dict[str, Any]:
    """Tariff 8 of the live registry, as ingested on 2026-12-24 (no VAT declared)."""
    return _tariff(
        [
            _element(
                _component("FLAT", "1.0100", step_size=1), _component("TIME", "2.5440", step_size=1)
            )
        ]
    )


def _cdr_time_and_parking() -> dict[str, Any]:
    """mod_cdrs step_size: charging at 1.00 EUR/h and parking at 2.00 EUR/h, both in
    steps of 10 minutes."""
    return _tariff(
        [
            _element(
                _component("TIME", "1.00", step_size=600),
                _component("PARKING_TIME", "2.00", step_size=600),
            )
        ]
    )


def _tariff_6() -> dict[str, Any]:
    """The spec's "€ 0.25 per kWh + start fee + max price" example (tariff_6)."""
    return _tariff(
        [
            _element(
                _component("FLAT", "0.50", vat="20"),
                _component("ENERGY", "0.25", vat="10", step_size=1),
            )
        ],
        max_price={"excl_vat": "10.00", "incl_vat": "11.00"},
    )


def test_the_net_is_rounded_to_the_cent() -> None:
    # Live tariff 8: FLAT 1.0100 EUR and 60 minutes at 2.5440 EUR/h are 3.554 EUR.
    result = estimate_session_cost(
        _live_tariff_8(), SessionInput(kwh=Decimal("10"), minutes=60, start_at=_at(12, 0))
    )
    assert result.net == Decimal("3.55")
    assert result.vat == Decimal("0.00")
    assert result.total == Decimal("3.55")


def test_vat_is_the_rounded_total_minus_the_rounded_net() -> None:
    # Live tariff 1: 10.4 kWh at 0.4245 EUR/kWh are 4.4148 EUR net and 4.679688 EUR
    # with 6 % VAT. The total is that amount rounded once, 4.68, and the VAT is what
    # it adds to the rounded net: 4.68 - 4.41 = 0.27. Rounded on its own, the VAT
    # (0.264888) would be 0.26, and the parts would add up to 4.67.
    result = estimate_session_cost(
        _live_tariff_1(), SessionInput(kwh=Decimal("10.4"), minutes=30, start_at=_at(12, 0))
    )
    assert result.net == Decimal("4.41")
    assert result.vat == Decimal("0.27")
    assert result.total == Decimal("4.68")


@pytest.mark.parametrize(
    ("tariff", "session", "lines"),
    [
        pytest.param(
            _live_tariff_8(),
            SessionInput(kwh=Decimal("10"), minutes=60, start_at=_at(12, 0)),
            {"TIME": "2.54", "FLAT": "1.01"},
            id="live-tariff-8",
        ),
        pytest.param(
            # 21 minutes of charging, 0.35 EUR, and 16 of parking billed as 20,
            # 0.666... EUR: 1.0166... net, so 1.02, and the cent goes to the parking.
            _cdr_time_and_parking(),
            SessionInput(kwh=Decimal("5"), minutes=21, start_at=_at(12, 0), parking_minutes=16),
            {"TIME": "0.35", "PARKING_TIME": "0.67"},
            id="cdr-charging-then-parking",
        ),
    ],
)
def test_breakdown_lines_are_cents_that_add_up_to_the_net(
    tariff: dict[str, Any], session: SessionInput, lines: dict[str, str]
) -> None:
    result = estimate_session_cost(tariff, session)
    assert _lines(result) == {type_: Decimal(amount) for type_, amount in lines.items()}
    assert sum((c.amount for c in result.breakdown), Decimal("0")) == result.net


def test_a_missing_cent_goes_to_the_line_with_the_largest_remainder() -> None:
    # 1 kWh at 0.333 EUR and FLAT 0.336 EUR: 0.669 EUR, so 0.67 net. Floored, the lines
    # give 0.33 + 0.33 = 0.66; the missing cent goes to FLAT, whose remainder (0.6 of a
    # cent) is larger than that of ENERGY (0.3 of a cent).
    tariff = _tariff([_element(_component("ENERGY", "0.333"), _component("FLAT", "0.336"))])
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("1"), minutes=30, start_at=_at(12, 0))
    )
    assert result.net == Decimal("0.67")
    assert _lines(result) == {"ENERGY": Decimal("0.33"), "FLAT": Decimal("0.34")}


def test_a_tie_between_remainders_goes_to_the_earlier_line() -> None:
    # 1 kWh at 0.005 EUR and FLAT 0.005 EUR: 0.01 net, and both lines floor to 0.00
    # with the same half-cent remainder. The cent goes to ENERGY, which comes first in
    # the breakdown (ENERGY, TIME, PARKING_TIME, FLAT).
    tariff = _tariff([_element(_component("ENERGY", "0.005"), _component("FLAT", "0.005"))])
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("1"), minutes=30, start_at=_at(12, 0))
    )
    assert result.net == Decimal("0.01")
    assert _lines(result) == {"ENERGY": Decimal("0.01"), "FLAT": Decimal("0.00")}


def test_an_exact_half_cent_rounds_up_after_a_time_of_use_split() -> None:
    # 24.5 kWh in 11 minutes from 16:50, at 0.61 EUR/kWh until 17:00 and 0.17 after:
    # 10/11 of the energy at 0.61 and 1/11 at 0.17 are 24.5 x 6.27 / 11 = 13.965 EUR
    # exactly, which rounds half up to 13.97. In 28-digit decimals the two shares of
    # 24.5 kWh are themselves rounded, the sum lands just under 13.965, and it rounds
    # down to 13.96.
    tariff = _tariff(
        [
            _element(
                _component("ENERGY", "0.61", step_size=1), start_time="00:00", end_time="17:00"
            ),
            _element(
                _component("ENERGY", "0.17", step_size=1), start_time="17:00", end_time="00:00"
            ),
        ]
    )
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("24.5"), minutes=11, start_at=_at(16, 50))
    )
    assert result.net == Decimal("13.97")
    assert result.total == Decimal("13.97")
    assert _lines(result) == {"ENERGY": Decimal("13.97")}


def test_a_capped_session_still_has_cent_lines_that_add_up_to_the_net() -> None:
    # tariff_6 with 50 kWh: 0.50 + 12.50 = 13.00 EUR net before the cap. ADR 0014
    # scales both lines by 10/13, to FLAT 0.3846... and ENERGY 9.6153...; floored they
    # give 0.38 + 9.61 = 9.99, and the cent goes to the larger remainder, ENERGY's.
    # The VAT on the scaled lines is 1.0384..., so the total before the incl_vat cap
    # is 11.04 and the VAT 11.04 - 10.00 = 1.04; the cap then holds the total at 11.00.
    result = estimate_session_cost(
        _tariff_6(), SessionInput(kwh=Decimal("50"), minutes=60, start_at=_at(12, 0))
    )
    assert _lines(result) == {"ENERGY": Decimal("9.62"), "FLAT": Decimal("0.38")}
    assert result.net == Decimal("10.00")
    assert result.vat == Decimal("1.04")
    assert result.total == Decimal("11.00")
    assert result.price_capped is True


@pytest.mark.parametrize(
    ("tariff", "session"),
    [
        pytest.param(
            _live_tariff_1(),
            SessionInput(kwh=Decimal("0"), minutes=0, start_at=_at(12, 0)),
            id="nothing-charged",
        ),
        pytest.param(
            _tariff([_element(_component("ENERGY", "0", vat="6", step_size=1))]),
            SessionInput(kwh=Decimal("10"), minutes=30, start_at=_at(12, 0)),
            id="free-energy",
        ),
        pytest.param(
            _tariff([_element(_component("ENERGY", "0.50", vat="6", step_size=1))]),
            SessionInput(kwh=Decimal("20"), minutes=30, start_at=_at(12, 0)),
            id="whole-euros",
        ),
        pytest.param(
            _tariff([_element(_component("ENERGY", "0.45", vat="6"))], min_price={"excl_vat": "5"}),
            SessionInput(kwh=Decimal("0"), minutes=0, start_at=_at(12, 0)),
            id="floor-as-a-cap-line",
        ),
        pytest.param(
            _tariff(
                [_element(_component("ENERGY", "0.45", vat="6"))],
                min_price={"incl_vat": "5.5555"},
            ),
            SessionInput(kwh=Decimal("1"), minutes=30, start_at=_at(12, 0)),
            id="four-decimal-incl-vat-floor",
        ),
    ],
)
def test_every_amount_is_given_in_cents(tariff: dict[str, Any], session: SessionInput) -> None:
    result = estimate_session_cost(tariff, session)
    for amount in _amounts(result):
        assert amount.as_tuple().exponent == -2, amount


def test_a_four_decimal_incl_vat_floor_is_rounded_like_any_total() -> None:
    # OCPI numbers carry up to 4 decimals. A floor of 5.5555 EUR incl. VAT raises a
    # 0.477 EUR session to 5.5555, which rounds half up to 5.56.
    tariff = _tariff(
        [_element(_component("ENERGY", "0.45", vat="6"))], min_price={"incl_vat": "5.5555"}
    )
    result = estimate_session_cost(
        tariff, SessionInput(kwh=Decimal("1"), minutes=30, start_at=_at(12, 0))
    )
    assert result.total == Decimal("5.56")
    assert result.price_capped is True


_PROPERTY_TARIFFS = {
    "live-tariff-1": _live_tariff_1(),
    "live-tariff-8": _live_tariff_8(),
    "cdr-time-and-parking": _cdr_time_and_parking(),
    "time-of-use-energy": _tariff(
        [
            _element(
                _component("ENERGY", "0.61", vat="6", step_size=1),
                _component("FLAT", "0.99", vat="24"),
                start_time="00:00",
                end_time="17:00",
            ),
            _element(
                _component("ENERGY", "0.17", vat="6", step_size=500),
                _component("TIME", "1.7", vat="24", step_size=60),
                start_time="17:00",
                end_time="00:00",
            ),
        ]
    ),
}


@pytest.mark.parametrize("name", sorted(_PROPERTY_TARIFFS))
def test_without_an_incl_vat_cap_the_parts_add_up_to_the_total(name: str) -> None:
    tariff = _PROPERTY_TARIFFS[name]
    for kwh, minutes, parking in product(
        (Decimal("0.1"), Decimal("5.4"), Decimal("24.5")), (1, 7, 21, 60, 99), (0, 7, 16)
    ):
        session = SessionInput(
            kwh=kwh, minutes=minutes, start_at=_at(16, 50), parking_minutes=parking
        )
        result = estimate_session_cost(tariff, session)
        assert result.net + result.vat == result.total, session
        assert sum((c.amount for c in result.breakdown), Decimal("0")) == result.net, session
        for amount in _amounts(result):
            assert amount.as_tuple().exponent == -2, (session, amount)
