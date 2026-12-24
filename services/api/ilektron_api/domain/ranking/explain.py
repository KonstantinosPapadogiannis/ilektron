# ruff: noqa: RUF001, RUF002 -- Greek copy and the formula's signs, not look-alike Latin letters.
"""Why the first option beats the second, from a template (features.md §M2, ADR 0026).

Both sides are in money (the charging price plus the organisation's per-km cost) and in
whole minutes (drive, wait and charge), the same numbers the ranking used. The minutes
saved are worth ``VOT × minutes / 60``; the first option's gain is that value less its
extra cost. The «costs more but saves time» sentence is the brief's own; the other kinds
are worded to match it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Kind = Literal[
    "costs_more_saves_time",
    "cheaper_and_faster",
    "cheaper_same_time",
    "same_cost_faster",
    "cheaper_but_slower",
    "tie",
]

_CENTS = Decimal("0.01")

_TEMPLATES: dict[str, dict[Kind, str]] = {
    "el": {
        "costs_more_saves_time": (
            "Ο {label} κοστίζει {money} € περισσότερο αλλά γλιτώνει {minutes} {minute_word}· "
            "με αξία χρόνου {vot} €/ώρα κερδίζει κατά {gain} €."
        ),
        "cheaper_and_faster": (
            "Ο {label} κοστίζει {money} € λιγότερο και γλιτώνει {minutes} {minute_word}."
        ),
        "cheaper_same_time": "Ο {label} κοστίζει {money} € λιγότερο, στον ίδιο χρόνο.",
        "same_cost_faster": "Ο {label} κοστίζει το ίδιο και γλιτώνει {minutes} {minute_word}.",
        "cheaper_but_slower": (
            "Ο {label} κοστίζει {money} € λιγότερο αν και αργεί {minutes} {minute_word}· "
            "με αξία χρόνου {vot} €/ώρα κερδίζει κατά {gain} €."
        ),
        "tie": "Ο {label} ισοβαθμεί με τον δεύτερο σε κόστος και χρόνο.",
    },
    "en": {
        "costs_more_saves_time": (
            "{label} costs €{money} more but saves {minutes} {minute_word}; "
            "with time valued at €{vot}/hour, it comes out €{gain} ahead."
        ),
        "cheaper_and_faster": "{label} costs €{money} less and saves {minutes} {minute_word}.",
        "cheaper_same_time": "{label} costs €{money} less, in the same time.",
        "same_cost_faster": "{label} costs the same and saves {minutes} {minute_word}.",
        "cheaper_but_slower": (
            "{label} costs €{money} less though it takes {minutes} {minute_word} longer; "
            "with time valued at €{vot}/hour, it comes out €{gain} ahead."
        ),
        "tie": "{label} ties with the second in cost and time.",
    },
}

_MINUTE_WORDS = {"el": ("λεπτό", "λεπτά"), "en": ("minute", "minutes")}


@dataclass(frozen=True)
class Side:
    """One option as the ranking priced it."""

    money_eur: Decimal
    minutes: int


@dataclass(frozen=True)
class Explanation:
    kind: Kind
    # The first option's money less the second's: positive when the first costs more.
    extra_cost_eur: Decimal
    # The second option's minutes less the first's: positive when the first is faster.
    minutes_saved: int
    vot_eur_h: Decimal
    time_value_eur: Decimal
    gain_eur: Decimal
    text: dict[str, str]


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def _amount(value: Decimal, lang: str) -> str:
    """Two decimals, grouped by thousands: «1.000,50» in Greek, "1,000.50" in English."""
    text = f"{_cents(abs(value)):,.2f}"
    if lang == "el":
        text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return text


def _rate(value: Decimal, lang: str) -> str:
    """A value of time: whole euros without decimals, otherwise as an amount."""
    if value == value.to_integral_value():
        return f"{int(value):,}".replace(",", "." if lang == "el" else ",")
    return _amount(value, lang)


def _kind(extra: Decimal, saved: int) -> Kind:
    if extra > 0:
        return "costs_more_saves_time"
    if extra < 0:
        if saved > 0:
            return "cheaper_and_faster"
        return "cheaper_same_time" if saved == 0 else "cheaper_but_slower"
    return "same_cost_faster" if saved > 0 else "tie"


def explain(
    first: Side, second: Side, *, vot_eur_h: Decimal, label: Mapping[str, str]
) -> Explanation:
    """``label`` names the first option per language, as it reads after the article:
    «σταθμός «Χ»» in Greek."""
    extra = first.money_eur - second.money_eur
    saved = second.minutes - first.minutes
    if extra - vot_eur_h * saved / 60 > 0:
        raise ValueError("the first option ranks below the second")
    time_value = _cents(vot_eur_h * saved / 60)
    gain = time_value - _cents(extra)
    kind = _kind(extra, saved)
    text = {}
    for lang, templates in _TEMPLATES.items():
        one, many = _MINUTE_WORDS[lang]
        text[lang] = templates[kind].format(
            label=label[lang],
            money=_amount(extra, lang),
            minutes=abs(saved),
            minute_word=one if abs(saved) == 1 else many,
            vot=_rate(vot_eur_h, lang),
            gain=_amount(gain, lang),
        )
    return Explanation(
        kind=kind,
        extra_cost_eur=_cents(extra),
        minutes_saved=saved,
        vot_eur_h=vot_eur_h,
        time_value_eur=time_value,
        gain_eur=gain,
        text=text,
    )
