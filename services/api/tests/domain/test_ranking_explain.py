# ruff: noqa: RUF001 -- Greek copy, not look-alike Latin letters.
"""The M2 explanation (features.md §M2): a template, never the LLM.

The golden case is the brief's own: B costs 4.10 € more but saves 18 minutes; at 20 €/h
those minutes are worth 6.00 €, so B comes out 1.90 € ahead.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from ilektron_api.domain.ranking.explain import Side, explain

B = {"el": "Β", "en": "B"}
VOT = Decimal("20")


def test_the_brief_example() -> None:
    e = explain(
        Side(money_eur=Decimal("14.10"), minutes=40),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label=B,
    )
    assert e.kind == "costs_more_saves_time"
    assert e.extra_cost_eur == Decimal("4.10")
    assert e.minutes_saved == 18
    assert e.time_value_eur == Decimal("6.00")
    assert e.gain_eur == Decimal("1.90")
    assert e.text["el"] == (
        "Ο Β κοστίζει 4,10 € περισσότερο αλλά γλιτώνει 18 λεπτά· "
        "με αξία χρόνου 20 €/ώρα κερδίζει κατά 1,90 €."
    )
    assert e.text["en"] == (
        "B costs €4.10 more but saves 18 minutes; "
        "with time valued at €20/hour, it comes out €1.90 ahead."
    )


def test_a_station_label_reads_in_both_languages() -> None:
    e = explain(
        Side(money_eur=Decimal("14.10"), minutes=40),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label={"el": "σταθμός «Πλατεία»", "en": "“Plateia”"},
    )
    assert e.text["el"].startswith("Ο σταθμός «Πλατεία» κοστίζει 4,10 € περισσότερο")
    assert e.text["en"].startswith("“Plateia” costs €4.10 more")


def test_cheaper_and_faster_needs_no_time_value() -> None:
    e = explain(
        Side(money_eur=Decimal("8.00"), minutes=30),
        Side(money_eur=Decimal("10.50"), minutes=31),
        vot_eur_h=VOT,
        label=B,
    )
    assert e.kind == "cheaper_and_faster"
    assert e.extra_cost_eur == Decimal("-2.50")
    assert e.minutes_saved == 1
    assert e.text["el"] == "Ο Β κοστίζει 2,50 € λιγότερο και γλιτώνει 1 λεπτό."
    assert e.text["en"] == "B costs €2.50 less and saves 1 minute."


def test_cheaper_but_slower_shows_what_the_time_costs() -> None:
    # 12 minutes at 20 €/h are 4.00 €; 5.00 € cheaper, so 1.00 € ahead.
    e = explain(
        Side(money_eur=Decimal("5.00"), minutes=70),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label=B,
    )
    assert e.kind == "cheaper_but_slower"
    assert e.minutes_saved == -12
    assert e.time_value_eur == Decimal("-4.00")
    assert e.gain_eur == Decimal("1.00")
    assert e.text["el"] == (
        "Ο Β κοστίζει 5,00 € λιγότερο αν και αργεί 12 λεπτά· "
        "με αξία χρόνου 20 €/ώρα κερδίζει κατά 1,00 €."
    )
    assert e.text["en"] == (
        "B costs €5.00 less though it takes 12 minutes longer; "
        "with time valued at €20/hour, it comes out €1.00 ahead."
    )


def test_same_money_or_same_time() -> None:
    faster = explain(
        Side(money_eur=Decimal("10.00"), minutes=50),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label=B,
    )
    assert faster.kind == "same_cost_faster"
    assert faster.text["el"] == "Ο Β κοστίζει το ίδιο και γλιτώνει 8 λεπτά."
    assert faster.text["en"] == "B costs the same and saves 8 minutes."

    cheaper = explain(
        Side(money_eur=Decimal("9.00"), minutes=58),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label=B,
    )
    assert cheaper.kind == "cheaper_same_time"
    assert cheaper.text["el"] == "Ο Β κοστίζει 1,00 € λιγότερο, στον ίδιο χρόνο."
    assert cheaper.text["en"] == "B costs €1.00 less, in the same time."

    tie = explain(
        Side(money_eur=Decimal("10.00"), minutes=58),
        Side(money_eur=Decimal("10.00"), minutes=58),
        vot_eur_h=VOT,
        label=B,
    )
    assert tie.kind == "tie"
    assert tie.text["el"] == "Ο Β ισοβαθμεί με τον δεύτερο σε κόστος και χρόνο."
    assert tie.text["en"] == "B ties with the second in cost and time."


def test_a_value_of_time_with_cents_and_large_amounts() -> None:
    # 30 minutes at 12.50 €/h are 6.25 €; 1,000.00 € more, so the sentence still reads.
    e = explain(
        Side(money_eur=Decimal("1005.00"), minutes=10),
        Side(money_eur=Decimal("5.00"), minutes=4810),
        vot_eur_h=Decimal("12.50"),
        label=B,
    )
    assert e.kind == "costs_more_saves_time"
    assert e.time_value_eur == Decimal("1000.00")
    assert e.gain_eur == Decimal("0.00")
    assert "κοστίζει 1.000,00 € περισσότερο" in e.text["el"]
    assert "με αξία χρόνου 12,50 €/ώρα" in e.text["el"]
    assert "costs €1,000.00 more" in e.text["en"]
    assert "€12.50/hour" in e.text["en"]


def test_the_first_cannot_cost_more_and_take_longer() -> None:
    with pytest.raises(ValueError, match="ranks below"):
        explain(
            Side(money_eur=Decimal("11.00"), minutes=60),
            Side(money_eur=Decimal("10.00"), minutes=58),
            vot_eur_h=VOT,
            label=B,
        )
