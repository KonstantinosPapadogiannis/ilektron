"""Decision 1 of Φ5, the rounding to the cent (ADR 0030): three checks of the tariff engine
in the working tree, two of them against the engine as REV had it (default 5457ad6, the
last commit before the change). Run from the repository root:

    uv run python docs/evidence/f5-d1-time-charge/rounding.py [REV]

1. Half-cent ties. A seeded search keeps the sessions whose exact cost is a whole number
   of cents and exactly a half, then compares each engine's total with that amount
   rounded half up. Case A prices charging and parking per hour, case B splits the
   energy between two time-of-use periods over an odd number of minutes.
2. An independent derivation. 30,000 seeded random single-element tariffs and sessions
   are priced again here, with exact fractions, from the OCPI rules the engine follows
   (ADR 0008, 0013, 0014). The engine must return the same net, total and VAT, the same
   line types, lines that add up to the net and lie within a cent of their exact amount,
   and two decimal places on every amount.
3. Time per estimate, both engines, on the same two sessions. It depends on the machine.
"""

from __future__ import annotations

import math
import random
import subprocess
import sys
import timeit
import types
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from functools import partial
from typing import Any
from zoneinfo import ZoneInfo

from ilektron_api.domain.tariffs import engine as new
from ilektron_api.domain.tariffs.model import SessionInput

REV = sys.argv[1] if len(sys.argv) > 1 else "5457ad6"
ENGINE = "services/api/ilektron_api/domain/tariffs/engine.py"
src = subprocess.run(  # noqa: S603 (fixed argv; REV is the caller's own argument)
    ["git", "show", f"{REV}:{ENGINE}"],  # noqa: S607
    capture_output=True,
    text=True,
    check=True,
).stdout
old = types.ModuleType("engine_old")
sys.modules["engine_old"] = old  # dataclasses look their module up there
exec(compile(src, f"{REV}:{ENGINE}", "exec"), old.__dict__)  # noqa: S102

ATHENS = ZoneInfo("Europe/Athens")
NOON = datetime(2026, 12, 28, 12, tzinfo=ATHENS)
HALF = Fraction(1, 2)


def half_up(amount: Fraction) -> Fraction:
    """``amount`` rounded half up to the cent, written out again from the definition."""
    cents = math.floor(abs(amount) * 100 + HALF)
    return Fraction(cents if amount >= 0 else -cents, 100)


def is_half_cent(amount: Fraction) -> bool:
    mills = amount * 1000
    return mills.denominator == 1 and mills.numerator % 10 == 5


def tariff_of(*elements: dict[str, Any]) -> dict[str, Any]:
    return {"currency": "EUR", "type": "AD_HOC_PAYMENT", "elements": list(elements)}


def ties_time_and_parking(rng: random.Random) -> list[tuple[dict[str, Any], SessionInput]]:
    found = []
    for _ in range(200_000):
        p1, p2 = rng.randint(1, 999), rng.randint(1, 999)  # cents per hour
        m1, m2 = rng.randint(1, 180), rng.randint(1, 180)  # minutes charging, parked
        if not is_half_cent(Fraction(m1 * p1 + m2 * p2, 6000)):
            continue
        components = [
            {"type": "TIME", "price": str(Decimal(p1) / 100), "step_size": 1},
            {"type": "PARKING_TIME", "price": str(Decimal(p2) / 100), "step_size": 1},
        ]
        session = SessionInput(kwh=Decimal(1), minutes=m1, start_at=NOON, parking_minutes=m2)
        found.append((tariff_of({"price_components": components}), session))
    return found


def ties_energy_split(rng: random.Random) -> list[tuple[dict[str, Any], SessionInput]]:
    odd = [7, 11, 13, 17, 19, 21, 23, 29, 31, 33, 37, 39, 41, 43, 47, 49, 51, 53, 57, 59, 61, 63]
    odd += [67, 69]
    found = []
    for _ in range(200_000):
        total = rng.choice(odd)
        before = rng.randint(1, total - 1)  # minutes before 17:00
        kwh = Decimal(rng.randint(1, 600)) / 10
        pa, pb = rng.randint(1, 99), rng.randint(1, 99)  # cents per kWh
        share = Fraction(before, total)
        exact = Fraction(kwh) * (share * Fraction(pa, 100) + (1 - share) * Fraction(pb, 100))
        if not is_half_cent(exact):
            continue
        start = 17 * 60 - before
        tariff = tariff_of(
            {
                "price_components": [{"type": "ENERGY", "price": str(Decimal(pa) / 100)}],
                "restrictions": {"start_time": "00:00", "end_time": "17:00"},
            },
            {
                "price_components": [{"type": "ENERGY", "price": str(Decimal(pb) / 100)}],
                "restrictions": {"start_time": "17:00", "end_time": "00:00"},
            },
        )
        start_at = datetime(2026, 12, 28, start // 60, start % 60, tzinfo=ATHENS)
        found.append((tariff, SessionInput(kwh=kwh, minutes=total, start_at=start_at)))
    return found


def exact_total(tariff: dict[str, Any], session: SessionInput) -> Fraction:
    """The exact cost of a tie case: no VAT, no step, no limits in either search."""
    if session.parking_minutes:
        time, parking = tariff["elements"][0]["price_components"]
        priced = session.minutes * Fraction(time["price"])
        priced += session.parking_minutes * Fraction(parking["price"])
        return priced / 60
    first, second = (e["price_components"][0] for e in tariff["elements"])
    start = session.start_at.hour * 60 + session.start_at.minute
    share = Fraction(17 * 60 - start, session.minutes)
    priced = share * Fraction(first["price"]) + (1 - share) * Fraction(second["price"])
    return Fraction(session.kwh) * priced


def check_ties() -> None:
    print("## 1. Half-cent ties: each engine's total against the exact amount rounded half up")
    rng = random.Random(7)  # noqa: S311 (seeded on purpose: the same cases on every run)
    for name, cases in (
        ("A, TIME and PARKING_TIME per hour", ties_time_and_parking(rng)),
        ("B, ENERGY split over an odd number of minutes", ties_energy_split(rng)),
    ):
        print(f"\ncase {name}: {len(cases)} ties")
        for label, module in ((f"{REV} (before)", old), ("working tree", new)):
            wrong = []
            for tariff, session in cases:
                want = half_up(exact_total(tariff, session))
                got = module.estimate_session_cost(tariff, session).total
                if Fraction(got) != want:
                    wrong.append((tariff, session, got, want))
            print(f"  {label}: {len(wrong)} totals off by a cent")
            for tariff, session, got, want in wrong[:3]:
                prices = [e["price_components"][0]["price"] for e in tariff["elements"]]
                start = session.start_at.strftime("%H:%M")
                print(
                    f"    {session.kwh} kWh in {session.minutes} min from {start}, ENERGY"
                    f" {' then '.join(prices)}: engine {got}, exact rounded {float(want):.2f}"
                )


def ceil_to(amount: Fraction, step: Fraction) -> Fraction:
    return math.ceil(amount / step) * step if step else amount


def derive(tariff: dict[str, Any], s: SessionInput) -> tuple[list[Any], Fraction, Fraction]:
    """Lines, capped net and VAT of a single-element tariff, from the rules themselves."""
    by_type = {c["type"]: c for c in tariff["elements"][0]["price_components"]}
    lines: list[tuple[str, Fraction, str | None]] = []
    if "ENERGY" in by_type and s.kwh > 0 and s.minutes > 0:
        c = by_type["ENERGY"]
        billed = ceil_to(Fraction(s.kwh), Fraction(c.get("step_size") or 0, 1000))
        lines.append(("ENERGY", billed * Fraction(c["price"]), c.get("vat")))
    parking_priced = "PARKING_TIME" in by_type and s.parking_minutes > 0
    if "TIME" in by_type and s.minutes > 0:
        c = by_type["TIME"]
        seconds = Fraction(s.minutes * 60)
        if not parking_priced:  # the one time step rounds the parking when it is priced
            seconds = ceil_to(seconds, Fraction(c.get("step_size") or 0))
        lines.append(("TIME", seconds * Fraction(c["price"]) / 3600, c.get("vat")))
    if parking_priced:
        c = by_type["PARKING_TIME"]
        seconds = ceil_to(Fraction(s.parking_minutes * 60), Fraction(c.get("step_size") or 0))
        lines.append(("PARKING_TIME", seconds * Fraction(c["price"]) / 3600, c.get("vat")))
    if "FLAT" in by_type:
        c = by_type["FLAT"]
        lines.append(("FLAT", Fraction(c["price"]), c.get("vat")))
    net = sum((amount for _, amount, _ in lines), Fraction(0))
    capped = net
    if "min_price" in tariff:
        capped = max(capped, Fraction(tariff["min_price"]["excl_vat"]))
    if "max_price" in tariff:
        capped = min(capped, Fraction(tariff["max_price"]["excl_vat"]))
    if capped != net:
        if net == 0:
            lines.append(("CAP", capped, None))
        else:
            lines = [(t, amount * capped / net, v) for t, amount, v in lines]
    vat = sum((a * Fraction(v) / 100 for _, a, v in lines if v is not None), Fraction(0))
    return lines, capped, vat


def random_case(rng: random.Random) -> tuple[dict[str, Any], SessionInput]:
    components = []
    for kind in rng.sample(["ENERGY", "TIME", "PARKING_TIME", "FLAT"], rng.randint(1, 4)):
        price = Decimal(rng.randint(0, 99_999)) / 10_000 * rng.choice([1, 1, 10])
        component: dict[str, Any] = {"type": kind, "price": str(price)}
        vat = rng.choice([None, "6", "13", "24", "5.2"])
        if vat is not None:
            component["vat"] = vat
        step = rng.choice([None, 1, 60, 300, 500, 900, 1000])
        if step is not None:
            component["step_size"] = step
        components.append(component)
    tariff = tariff_of({"price_components": components})
    if rng.random() < 0.2:
        tariff["min_price"] = {"excl_vat": str(Decimal(rng.randint(0, 900)) / 100)}
    if rng.random() < 0.2:
        tariff["max_price"] = {"excl_vat": str(Decimal(rng.randint(100, 3000)) / 100)}
    session = SessionInput(
        kwh=Decimal(rng.randint(0, 80_000)) / 1000,
        minutes=rng.randint(0, 240),
        start_at=NOON,
        parking_minutes=rng.choice([0, 0, rng.randint(1, 120)]),
    )
    return tariff, session


def check_against_derivation(count: int = 30_000) -> None:
    print(f"\n## 2. The working tree against an independent exact derivation, {count} cases")
    rng = random.Random(25_122_026)  # noqa: S311 (seeded on purpose: the same cases on every run)
    mismatches = []
    capped = with_vat = 0
    for _ in range(count):
        tariff, session = random_case(rng)
        lines, net, vat = derive(tariff, session)
        r = new.estimate_session_cost(tariff, session)
        capped += r.price_capped
        with_vat += vat > 0
        want_net, want_total = half_up(net), half_up(net + vat)
        amounts = [r.net, r.vat, r.total, *(c.amount for c in r.breakdown)]
        ok = (
            Fraction(r.net) == want_net
            and Fraction(r.total) == want_total
            and Fraction(r.vat) == want_total - want_net
            and [c.type for c in r.breakdown] == [t for t, _, _ in lines]
            and sum(Fraction(c.amount) for c in r.breakdown) == Fraction(r.net)
            and all(
                abs(Fraction(c.amount) - exact) < Fraction(1, 100)
                for c, (_, exact, _) in zip(r.breakdown, lines, strict=True)
            )
            and all(a.as_tuple().exponent == -2 for a in amounts)
        )
        if not ok:
            mismatches.append((tariff, session, r))
    print(f"  {count} cases ({capped} with a cap that binds, {with_vat} with VAT above zero):")
    print(f"  {len(mismatches)} mismatches")
    for tariff, session, r in mismatches[:3]:
        print("   ", tariff, session, r)


def check_time() -> None:
    print("\n## 3. Time per estimate (2,000 runs each; depends on the machine)")
    energy_only = tariff_of(
        {"price_components": [{"type": "ENERGY", "price": "0.4245", "vat": "6", "step_size": 1}]}
    )
    two_periods = tariff_of(
        {
            "price_components": [
                {"type": "ENERGY", "price": "0.61", "vat": "6", "step_size": 1},
                {"type": "FLAT", "price": "1.01"},
            ],
            "restrictions": {"start_time": "00:00", "end_time": "17:00"},
        },
        {
            "price_components": [
                {"type": "ENERGY", "price": "0.17", "vat": "6", "step_size": 500},
                {"type": "TIME", "price": "2.544", "vat": "24", "step_size": 60},
            ],
            "restrictions": {"start_time": "17:00", "end_time": "00:00"},
        },
    )
    session = SessionInput(
        kwh=Decimal("24.5"), minutes=61, start_at=datetime(2026, 12, 28, 16, 30, tzinfo=ATHENS)
    )
    for name, tariff in (("energy only", energy_only), ("two periods", two_periods)):
        for label, module in ((f"{REV} (before)", old), ("working tree", new)):
            run = partial(module.estimate_session_cost, tariff, session)
            seconds = timeit.timeit(run, number=2000)
            print(f"  {name}, {label}: {seconds / 2000 * 1e6:.1f} µs per estimate")


if __name__ == "__main__":
    print(f"# Decision 1 of Φ5, rounding to the cent: the working tree against {REV}\n")
    check_ties()
    check_against_derivation()
    check_time()
