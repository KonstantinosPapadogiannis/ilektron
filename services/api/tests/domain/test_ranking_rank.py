# ruff: noqa: RUF001, RUF003 -- Greek station names and the brief's ×, not look-alike Latin letters.
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

import pytest

from ilektron_api.domain.ranking.charging import LossBand, Losses, Vehicle
from ilektron_api.domain.ranking.rank import (
    Leg,
    Plug,
    Query,
    Ranking,
    Site,
    Weights,
    rank,
    screen,
)

LOSSES = Losses(ac=(LossBand(0, 0.242), LossBand(4.1, 0.128), LossBand(11, 0.070)), dc=0.10)
# A flat 150 kW curve: 20 % to 80 % of 60 kWh is 36 kWh stored and 40 kWh billed, in
# 48 minutes at 50 kW, 24 at 100 kW and 16 at 150 kW (10 % DC loss).
CAR = Vehicle(
    usable_kwh=60,
    obc_kw=11,
    ac_phases=3,
    ac_ports=("type2",),
    dc_ports=("ccs",),
    dc_max_kw=150,
    dc_curve=((0, 150), (100, 150)),
)
DEPART = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)  # Monday, 12:00 in Athens
CCS, T2, CHADEMO = "IEC_62196_T2_COMBO", "IEC_62196_T2", "CHADEMO"
ALWAYS: dict[str, Any] = {"twentyfourseven": True}


def flat(eur: str) -> dict[str, Any]:
    """One flat fee, no VAT declared: the session's total is the fee."""
    component = {"type": "FLAT", "price": eur}
    return {
        "currency": "EUR",
        "type": "AD_HOC_PAYMENT",
        "elements": [{"price_components": [component]}],
    }


def per_kwh(eur: str) -> dict[str, Any]:
    component = {"type": "ENERGY", "price": eur, "vat": "24", "step_size": 1}
    return {
        "currency": "EUR",
        "type": "AD_HOC_PAYMENT",
        "elements": [{"price_components": [component]}],
    }


# Night energy at 0.20 €/kWh from 00:00 to 07:00 local time, 0.60 €/kWh otherwise.
NIGHT_AND_DAY: dict[str, Any] = {
    "currency": "EUR",
    "type": "AD_HOC_PAYMENT",
    "elements": [
        {
            "price_components": [{"type": "ENERGY", "price": "0.20", "vat": "24"}],
            "restrictions": {"start_time": "00:00", "end_time": "07:00"},
        },
        {"price_components": [{"type": "ENERGY", "price": "0.60", "vat": "24"}]},
    ],
}

# 40 kWh billed at 0.50 €/kWh is 20.00 net and 24.80 with VAT.
TARIFFS: dict[int, dict[str, Any]] = {
    1: per_kwh("0.50"),
    2: flat("30.00"),
    3: flat("14.10"),
    4: flat("10.00"),
    5: flat("90.00"),
    6: flat("1.00"),
    7: NIGHT_AND_DAY,
    8: {**flat("5.00"), "currency": "BGN"},
}


def plug(
    connector_id: int = 1,
    *,
    standard: str = CCS,
    power_type: str = "DC",
    kw: float | None = 50.0,
    status: str = "AVAILABLE",
    parking: Sequence[str] = (),
    tariffs: Sequence[int] = (1,),
) -> Plug:
    return Plug(
        connector_id=connector_id,
        evse_id=100 + connector_id,
        standard=standard,
        power_type=power_type,
        kw=kw,
        status=status,
        stale=False,
        parking_restrictions=tuple(parking),
        tariff_ids=tuple(tariffs),
    )


def site(
    site_id: str = "S1",
    *plugs: Plug,
    hours: Mapping[str, Any] | None = ALWAYS,
    zone: str | None = "Europe/Athens",
    name: str | None = None,
    doubt: Literal["position", "address"] | None = None,
) -> Site:
    return Site(
        id=site_id,
        name=name or site_id,
        address="Leoforos 1",
        city="Heraklion",
        lat=35.33,
        lon=25.14,
        brand=None,
        time_zone=zone,
        opening_times=hours,
        plugs=plugs or (plug(),),
        doubt=doubt,
    )


def query(**changes: Any) -> Query:
    values: dict[str, Any] = {
        "vehicle": CAR,
        "soc_from": 20,
        "soc_to": 80,
        "departure_at": DEPART,
        "weights": Weights(vot_eur_h=Decimal(20), detour_eur_km=Decimal(0)),
        "losses": LOSSES,
        "sockets": None,
        "public_only": True,
        "limit": 6,
    }
    values.update(changes)
    return Query(**values)


def leg(minutes: float, km: float = 1.0) -> Leg:
    return Leg(seconds=minutes * 60, metres=km * 1000)


def run(
    sites: Sequence[Site],
    legs: Mapping[str, Leg | None] | None = None,
    **changes: Any,
) -> Ranking:
    q = query(**changes)
    routes = legs if legs is not None else {s.id: leg(10) for s in sites}
    return rank(screen(sites, q), routes, TARIFFS, q)


def ids(ranking: Ranking) -> list[str]:
    return [o.site.id for o in ranking.options]


def excluded(ranking: Ranking) -> dict[str, int]:
    return {stage: n for stage, n in ranking.excluded.items() if n}


# --- which stations are left out, and why ----------------------------------------


def test_a_station_with_no_connector_the_car_can_use_is_incompatible() -> None:
    ranking = run([site("S1", plug(standard=CHADEMO))])

    assert ranking.options == ()
    assert ranking.considered == 1
    assert excluded(ranking) == {"incompatible": 1}


def test_the_socket_filter_leaves_out_the_other_sockets() -> None:
    sites = [
        site("S1", plug(standard=CCS)),
        site("S2", plug(standard=T2, power_type="AC_3_PHASE", kw=22)),
    ]

    ranking = run(sites, sockets=frozenset({T2}))

    assert ids(ranking) == ["S2"]
    assert ranking.options[0].charge.current == "AC"
    assert excluded(ranking) == {"incompatible": 1}


@pytest.mark.parametrize("status", ["OUTOFORDER", "INOPERATIVE", "PLANNED", "REMOVED"])
def test_a_station_whose_connectors_cannot_charge_is_out_of_service(status: str) -> None:
    ranking = run([site("S1", plug(status=status))])

    assert excluded(ranking) == {"out_of_service": 1}


@pytest.mark.parametrize("parking", ["CUSTOMERS", "DISABLED"])
def test_customers_and_disabled_parking_is_left_out_for_public_charging(parking: str) -> None:
    sites = [site("S1", plug(parking=[parking]))]

    assert excluded(run(sites)) == {"restricted": 1}
    assert ids(run(sites, public_only=False)) == ["S1"]


def test_motorcycle_parking_is_left_out_even_beyond_public_charging() -> None:
    ranking = run([site("S1", plug(parking=["MOTORCYCLES"]))], public_only=False)

    assert excluded(ranking) == {"restricted": 1}


def test_a_station_counts_once_at_the_furthest_stage_its_connectors_reached() -> None:
    sites = [site("S1", plug(1, standard=CHADEMO), plug(2, status="OUTOFORDER"))]

    assert excluded(run(sites)) == {"out_of_service": 1}


def test_a_station_with_no_road_to_it_is_unreachable() -> None:
    ranking = run([site("S1"), site("S2")], legs={"S1": None})

    assert excluded(ranking) == {"unreachable": 2}


def test_a_station_that_closes_during_the_charge_is_closed() -> None:
    # Open 08:00-12:30 on Mondays; arrival 12:10, and 48 minutes of charging end 12:58.
    hours = {"regular_hours": [{"weekday": 1, "period_begin": "08:00", "period_end": "12:30"}]}

    ranking = run([site("S1", hours=hours)])

    assert excluded(ranking) == {"closed": 1}


def test_a_station_open_for_its_fast_connector_only_offers_that_one() -> None:
    hours = {"regular_hours": [{"weekday": 1, "period_begin": "08:00", "period_end": "12:30"}]}
    sites = [site("S1", plug(1, kw=50), plug(2, kw=150), hours=hours)]

    ranking = run(sites)

    assert [o.plug.connector_id for o in ranking.options] == [2]
    assert ranking.options[0].opening == "open"


def test_a_station_without_opening_hours_is_kept_and_flagged() -> None:
    ranking = run([site("S1", hours=None)])

    assert ranking.options[0].opening == "unknown"


def test_a_station_whose_point_is_in_doubt_is_left_out_and_counted() -> None:
    # Its pin is somewhere else (ADR 0033): a road to it would lead to the wrong place.
    sites = [site("S1"), site("S2", doubt="position")]

    screened = screen(sites, query())
    ranking = run(sites)

    assert [c.site.id for c in screened.candidates] == ["S1"]
    assert ids(ranking) == ["S1"]
    assert excluded(ranking) == {"position_doubt": 1}


def test_a_doubtful_point_is_counted_only_where_the_car_could_have_charged() -> None:
    sites = [
        site("S1", plug(standard=CHADEMO), doubt="position"),
        site("S2", plug(status="OUTOFORDER"), doubt="position"),
        site("S3", plug(parking=["MOTORCYCLES"]), doubt="position"),
    ]

    assert excluded(run(sites)) == {"incompatible": 1, "out_of_service": 1, "restricted": 1}


def test_a_station_whose_address_is_in_doubt_is_ranked_as_usual() -> None:
    ranking = run([site("S1", doubt="address")])

    assert ids(ranking) == ["S1"]
    assert excluded(ranking) == {}


def test_screening_only_keeps_the_stations_worth_routing_to() -> None:
    sites = [site("S1"), site("S2", plug(standard=CHADEMO)), site("S3", plug(status="INOPERATIVE"))]

    screened = screen(sites, query())

    assert [c.site.id for c in screened.candidates] == ["S1"]
    assert screened.considered == 3


# --- what each option costs -------------------------------------------------------


def test_the_generalized_cost_adds_price_time_and_kilometres() -> None:
    weights = Weights(vot_eur_h=Decimal(20), detour_eur_km=Decimal("0.2"))

    option = run([site("S1")], legs={"S1": leg(10, km=12.5)}, weights=weights).options[0]

    assert (option.drive_minutes, option.wait_minutes, option.charge_minutes) == (10, 0, 48)
    assert option.minutes == 58
    assert option.drive_metres == 12_500
    assert option.price is not None
    assert option.price.high_eur == Decimal("24.80")
    # 24.80 + 0.2 €/km × 12.5 km = 27.30; plus 20 €/h × 58 min = 19.33.
    assert option.money_eur == Decimal("27.30")
    assert option.cost_eur == Decimal("46.63")
    assert option.arrive_at == datetime(2026, 12, 21, 10, 10, tzinfo=UTC)


def test_minutes_are_whole_and_rounded_up() -> None:
    option = run([site("S1")], legs={"S1": Leg(seconds=601, metres=1000)}).options[0]

    assert option.drive_minutes == 11


@pytest.mark.parametrize("status", ["CHARGING", "BLOCKED", "RESERVED", "UNKNOWN"])
def test_a_busy_or_unknown_connector_waits_an_unknown_time(status: str) -> None:
    option = run([site("S1", plug(status=status))]).options[0]

    assert option.wait_minutes is None
    assert option.minutes is None
    assert option.cost_eur is None
    assert option.money_eur == Decimal("24.80")


def test_several_tariffs_rank_on_the_dearest_and_show_the_range() -> None:
    option = run([site("S1", plug(tariffs=(1, 2)))]).options[0]

    assert option.price is not None
    assert (option.price.low_eur, option.price.high_eur) == (Decimal("24.80"), Decimal("30.00"))
    assert option.price.tariffs == 2
    assert option.price.vat_declared is False
    assert option.money_eur == Decimal("30.00")


def test_a_connector_without_a_tariff_has_no_price() -> None:
    option = run([site("S1", plug(tariffs=()))]).options[0]

    assert option.price is None
    assert option.money_eur is None
    assert option.cost_eur is None


def test_a_tariff_in_another_currency_leaves_the_price_unknown() -> None:
    option = run([site("S1", plug(tariffs=(1, 8)))]).options[0]

    assert option.price is None


def test_a_time_of_use_tariff_is_priced_at_each_station_s_local_time() -> None:
    # 05:40 UTC: 07:40 in Athens (day energy), 05:40 in Lisbon (night energy).
    sites = [
        site("ATH", plug(tariffs=(7,)), zone="Europe/Athens"),
        site("LIS", plug(tariffs=(7,)), zone="Europe/Lisbon"),
    ]
    depart = datetime(2026, 12, 21, 5, 30, tzinfo=UTC)

    prices = {o.site.id: o.price for o in run(sites, departure_at=depart).options}

    assert prices["ATH"] is not None and prices["LIS"] is not None
    assert prices["ATH"].high_eur == Decimal("29.76")  # 40 kWh × 0.60 + 24 %
    assert prices["LIS"].high_eur == Decimal("9.92")  # 40 kWh × 0.20 + 24 %


# --- the order --------------------------------------------------------------------


def test_the_brief_golden_puts_the_dearer_faster_station_first() -> None:
    # Β: 14.10 € in 16 + 24 = 40 minutes; Α: 10.00 € in 10 + 48 = 58 minutes, at 20 €/h.
    sites = [
        site("A", plug(1, kw=50, tariffs=(4,)), name="Α"),
        site("B", plug(2, kw=100, tariffs=(3,)), name="Β"),
    ]

    ranking = run(sites, legs={"A": leg(10), "B": leg(16)})

    assert ids(ranking) == ["B", "A"]
    assert [o.minutes for o in ranking.options] == [40, 58]
    assert ranking.explanation is not None
    assert ranking.explanation.text["el"] == (
        "Ο σταθμός «Β» κοστίζει 4,10 € περισσότερο αλλά γλιτώνει 18 λεπτά· "
        "με αξία χρόνου 20 €/ώρα κερδίζει κατά 1,90 €."
    )
    assert ranking.explanation.text["en"] == (
        "Β costs €4.10 more but saves 18 minutes; "
        "with time valued at €20/hour, it comes out €1.90 ahead."
    )
    assert ranking.explanation.gain_eur == Decimal("1.90")


def test_known_waits_come_first_then_known_prices_whatever_the_cost() -> None:
    sites = [
        site("busy-unpriced", plug(status="CHARGING", tariffs=())),
        site("busy", plug(status="CHARGING", tariffs=(6,))),
        site("unpriced", plug(tariffs=())),
        site("dear", plug(tariffs=(5,))),
    ]
    legs = {"busy-unpriced": leg(1), "busy": leg(1), "unpriced": leg(5), "dear": leg(30)}

    assert ids(run(sites, legs=legs)) == ["dear", "unpriced", "busy", "busy-unpriced"]


def test_equal_costs_go_to_the_shorter_drive_then_to_the_station_id() -> None:
    sites = [site("S0"), site("S2"), site("S1")]
    legs = {"S0": leg(10, km=8), "S2": leg(10, km=5), "S1": leg(10, km=5)}

    assert ids(run(sites, legs=legs)) == ["S1", "S2", "S0"]


def test_each_station_offers_its_best_connector_once() -> None:
    ranking = run([site("S1", plug(1, kw=50), plug(2, kw=150))])

    assert [(o.site.id, o.plug.connector_id) for o in ranking.options] == [("S1", 2)]
    assert ranking.options[0].charge_minutes == 16


def test_the_limit_keeps_the_best_stations() -> None:
    sites = [site("S1"), site("S2"), site("S3")]
    legs = {"S1": leg(30), "S2": leg(10), "S3": leg(20)}

    ranking = run(sites, legs=legs, limit=2)

    assert ids(ranking) == ["S2", "S3"]
    assert ranking.considered == 3


def test_no_explanation_unless_both_leaders_have_a_known_wait_and_price() -> None:
    sites = [site("S1"), site("S2", plug(tariffs=()))]

    assert run(sites, legs={"S1": leg(10), "S2": leg(20)}).explanation is None
    assert run([site("S1")]).explanation is None


def test_the_departure_must_carry_its_time_zone() -> None:
    with pytest.raises(ValueError, match="departure_at"):
        query(departure_at=datetime(2026, 12, 21, 12, 0))  # noqa: DTZ001
