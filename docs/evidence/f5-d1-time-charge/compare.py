"""Decision 1 of Φ5: what the three commits of the fix (a51d144, 5457ad6, d72c51a) changed
in the estimates of the live tariffs, and that they changed nothing else. Run from the
repository root, once sweep.py has written before.json (on e514412) and after.json:

    uv run python docs/evidence/f5-d1-time-charge/compare.py [REV]

1. Both sweeps are made again: before.json must equal the engine of REV (default e514412,
   the last commit before the fix) run on snapshot.json, and after.json the engine in
   the working tree.
2. after.json follows from before.json by the rules of the fix alone. Every TIME and
   PARKING_TIME line of before.json is divided by 60 (a51d144: OCPI prices time per hour),
   the lines are added up exactly, and the amounts are rounded as ADR 0030 says
   (d72c51a): the net, the net plus VAT once, VAT as their difference, and the lines in
   cents by largest remainder, the earlier line first on a tie. 5457ad6 changes nothing
   here: no live tariff has restrictions, and every session lasts whole minutes, which a
   step of 1 or 60 seconds leaves as they are.
3. The totals that changed, by tariff and session, and the stations of those tariffs.
   Every other total must be the same to the cent.
4. The dev API, from the answers live.sh kept before and after the fix. Every estimate
   must equal the engine the API ran, on the tariff of snapshot.json: the engine of REV
   before the fix and the engine of the working tree after it. The rankings and
   handover plans show where the stations of the changed tariffs stand, and that the
   price of every other option that charges the same energy in the same minutes both
   times stayed the same.
"""

from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import sys
import types
from datetime import datetime
from decimal import Context, Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
REV = sys.argv[1] if len(sys.argv) > 1 else "e514412"
ENGINE = "services/api/ilektron_api/domain/tariffs/engine.py"
TIME_TYPES = ("TIME", "PARKING_TIME")
# The engine before the fix worked in Decimal with 28 significant digits, which leaves
# noise in the last places of some amounts (TIME 432.0000000000000000000000001). Read
# back to 20 places, the amounts of before.json are exact again: their true values are
# prices with at most four decimals times whole kWh or minutes.
PLACES = Decimal("1e-20")
WIDE = Context(prec=60)
ATHENS = ZoneInfo("Europe/Athens")
LIVE_START = datetime(2026, 12, 28, 12, 0, tzinfo=ATHENS)  # live.sh's START
LIVE_ROW = re.compile(r'^\s*"(\d+) (\d+) (\d+) (\d+) (.+)"$', re.MULTILINE)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv; REV is the caller's own argument)
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )


def engine_at(rev: str) -> types.ModuleType:
    shown = git("show", f"{rev}:{ENGINE}")
    if shown.returncode != 0:
        sys.exit(shown.stderr)
    module = types.ModuleType("engine_old")
    sys.modules["engine_old"] = module  # dataclasses look their module up there
    exec(compile(shown.stdout, f"{rev}:{ENGINE}", "exec"), module.__dict__)  # noqa: S102
    return module


def load_sweep() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("sweep", HERE / "sweep.py")
    if spec is None or spec.loader is None:
        sys.exit("cannot load sweep.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["sweep"] = module
    spec.loader.exec_module(module)
    return module


def cents(amount: Fraction) -> int:
    """``amount`` in whole cents, rounded half up, written out again from the definition."""
    rounded = math.floor(abs(amount) * 100 + Fraction(1, 2))
    return rounded if amount >= 0 else -rounded


def money(amount_in_cents: int) -> str:
    sign = "-" if amount_in_cents < 0 else ""
    whole, part = divmod(abs(amount_in_cents), 100)
    return f"{sign}{whole}.{part:02d}"


def largest_remainder(amounts: list[Fraction], net_cents: int) -> list[int]:
    floors = [math.floor(amount * 100) for amount in amounts]
    order = sorted(range(len(amounts)), key=lambda i: (floors[i] - amounts[i] * 100, i))
    for i in order[: net_cents - sum(floors)]:
        floors[i] += 1
    return floors


def exact(amount: str) -> tuple[Fraction, bool]:
    """An amount of before.json, exact, and whether 20 places were enough to read it."""
    value = Decimal(amount)
    read = value.quantize(PLACES, context=WIDE)
    return Fraction(read), abs(value - read) < Decimal("1e-21")


def expected_after(before: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    problems = []
    amounts = []
    for line in before["breakdown"]:
        amount, clean = exact(line["amount"])
        if not clean:
            problems.append(f"{line['type']} {line['amount']} needs more than 20 places")
        amounts.append(amount / 60 if line["type"] in TIME_TYPES else amount)
    rates = [line["vat_rate"] for line in before["breakdown"]]
    net = sum(amounts, Fraction(0))
    vat = sum(
        (a * Fraction(r) / 100 for a, r in zip(amounts, rates, strict=True) if r is not None),
        Fraction(0),
    )
    net_cents, total_cents = cents(net), cents(net + vat)
    lines = largest_remainder(amounts, net_cents)
    return {
        "net": money(net_cents),
        "vat": money(total_cents - net_cents),
        "total": money(total_cents),
        "vat_declared": before["vat_declared"],
        "price_capped": False,
        "breakdown": [
            {"type": line["type"], "amount": money(c), "vat_rate": line["vat_rate"]}
            for line, c in zip(before["breakdown"], lines, strict=True)
        ],
    }, problems


def lines_text(estimate: dict[str, Any]) -> str:
    return ", ".join(f"{line['type']} {line['amount']}" for line in estimate["breakdown"])


def short(amount: str) -> str:
    """A before.json amount without the old engine's noise, for reading."""
    value, _ = exact(amount)
    return format((Decimal(value.numerator) / Decimal(value.denominator)).normalize(), "f")


def plural(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def tariff_text(row: dict[str, Any]) -> str:
    parts = []
    for i, element in enumerate(row["elements"], start=1):
        components = ", ".join(
            f"{c['type']} {c['price']}{' €/h' if c['type'] in TIME_TYPES else ''}"
            f" step {c['step_size']}"
            for c in element["price_components"]
        )
        parts.append(f"element {i}: {components}")
    vats = {str(c.get("vat")) for e in row["elements"] for c in e["price_components"]}
    vat = "VAT not declared" if vats == {"None"} else f"VAT {', '.join(sorted(vats))} %"
    return f"{'; '.join(parts)}; {vat}"


def shadowed(row: dict[str, Any]) -> list[str]:
    """Time prices above zero that an earlier element without restrictions always hides:
    the engine, like OCPI, takes each component from the first element that has it."""
    notes = []
    for kind in TIME_TYPES:
        holders = [
            (i, c)
            for i, element in enumerate(row["elements"], start=1)
            for c in element["price_components"]
            if c["type"] == kind
        ]
        if not holders:
            continue
        first, component = holders[0]
        if row["elements"][first - 1].get("restrictions") or Decimal(component["price"]) != 0:
            continue
        paid = [f"{c['price']} €/h in element {i}" for i, c in holders[1:] if Decimal(c["price"])]
        if paid:
            notes.append(
                f"{kind} at {', '.join(paid)} never applies: element {first} prices it at 0"
                " at all times"
            )
    return notes


def main() -> None:
    snapshot = json.loads((HERE / "snapshot.json").read_text())
    before = json.loads((HERE / "before.json").read_text())
    after = json.loads((HERE / "after.json").read_text())
    rows = {str(row["id"]): row for row in snapshot["tariffs"]}
    names = list(before["sessions"])
    count = len(rows) * len(names)

    print("# Decision 1 of Φ5: the estimates of every live tariff, before and after the fix")
    print()
    capped = [i for i, row in rows.items() if row.get("min_price") or row.get("max_price")]
    print(
        f"snapshot.json: {len(rows)} tariffs on connectors of the dev database at"
        f" {snapshot['snapshot_at']}, {len(capped)} with min_price or max_price; each priced"
        " over these sessions, from Monday 28/12/2026, Athens time:"
    )
    for name, s in before["sessions"].items():
        parked = f", then {s['parking_minutes']} min parked" if s["parking_minutes"] else ""
        print(f"  {name}: {s['kwh']} kWh in {s['minutes']} min from {s['start_at'][11:16]}{parked}")

    print()
    print("## 1. Both sweeps made again")
    sweep = load_sweep()
    old = engine_at(REV)
    again = sweep.sweep(old.estimate_session_cost)
    same = sum(again[t][n] == before["tariffs"][t][n] for t in rows for n in names)
    print(f"  before.json against the engine of {REV}: {same} of {count} estimates the same")
    head = git("rev-parse", "--short", "HEAD").stdout.strip()
    clean = git("diff", "--quiet", "HEAD", "--", "services/api/ilektron_api").returncode == 0
    again = sweep.sweep()
    same = sum(again[t][n] == after["tariffs"][t][n] for t in rows for n in names)
    state = "no changes" if clean else "UNCOMMITTED CHANGES"
    print(
        f"  after.json against the working tree (HEAD {head}, {state} under"
        f" services/api/ilektron_api): {same} of {count} estimates the same"
    )

    print()
    print("## 2. after.json from before.json: TIME and PARKING_TIME / 60, rounded as ADR 0030")
    differences = []
    unreadable = []
    for t in rows:
        for n in names:
            b, a = before["tariffs"][t][n], after["tariffs"][t][n]
            if b["price_capped"] or a["price_capped"]:
                differences.append((t, n, "capped: not reconstructed", a))
                continue
            want, problems = expected_after(b)
            unreadable += [f"tariff {t} {n}: {p}" for p in problems]
            if want != a:
                differences.append((t, n, want, a))
    print(f"  {count} estimates, {len(differences)} differences")
    for t, n, want, a in differences[:10]:
        print(f"    tariff {t} {n}: expected {want}, after.json {a}")
    print(f"  amounts that 20 places did not read exactly: {len(unreadable)}")
    for problem in unreadable[:10]:
        print(f"    {problem}")

    print()
    print("## 3. Totals that changed")
    changed = [
        (t, n)
        for t in rows
        for n in names
        if Decimal(before["tariffs"][t][n]["total"]) != Decimal(after["tariffs"][t][n]["total"])
    ]
    changed_tariffs = sorted({t for t, _ in changed}, key=int)
    timed = sorted(
        {
            t
            for t in rows
            for n in names
            for line in before["tariffs"][t][n]["breakdown"]
            if line["type"] in TIME_TYPES and Decimal(line["amount"]) > 0
        },
        key=int,
    )
    print(
        f"  {len(changed)} of {count} totals changed, on tariffs {', '.join(changed_tariffs)}."
        f" Tariffs whose estimates carry a time charge above zero: {', '.join(timed)}"
        f" ({'the same' if changed_tariffs == timed else 'NOT THE SAME'})."
    )
    print(f"  The other {count - len(changed)} totals are the same to the cent.")
    for t in changed_tariffs:
        row = rows[t]
        print()
        print(
            f"  tariff {t} ({', '.join(row['operators'])}):"
            f" {plural(row['visible_stations'], 'visible station')},"
            f" {plural(row['visible_connectors'], 'connector')}"
        )
        print(f"    {tariff_text(row)}")
        for note in shadowed(row):
            print(f"    {note}")
        for n in names:
            b, a = before["tariffs"][t][n], after["tariffs"][t][n]
            old_lines = ", ".join(f"{x['type']} {short(x['amount'])}" for x in b["breakdown"])
            print(
                f"    {n:<14} {b['total']:>7} -> {a['total']:>5}   before {old_lines};"
                f" after {lines_text(a)}, net {a['net']}, VAT {a['vat']}"
            )
    pairs = [(t, s["id"]) for t in changed_tariffs for s in rows[t]["stations"] or []]
    print()
    print(
        f"  Stations: {len(pairs)} tariff-station pairs, {len({s for _, s in pairs})} distinct"
        " visible stations"
    )
    for t, row in rows.items():
        if t in changed_tariffs or not row["paid_time"]:
            continue
        print(
            f"  tariff {t} ({', '.join(row['operators'])},"
            f" {plural(row['visible_stations'], 'visible station')}) has a time price above"
            " zero but no estimate charges it:"
        )
        for note in shadowed(row):
            print(f"    {note}")
    changed_rows = {t: rows[t] for t in changed_tariffs}

    rounded_only = [
        (t, n)
        for t in rows
        for n in names
        if (t, n) not in changed
        and (
            before["tariffs"][t][n]["net"] != after["tariffs"][t][n]["net"]
            or before["tariffs"][t][n]["vat"] != after["tariffs"][t][n]["vat"]
        )
    ]
    print()
    print(
        f"  Of the {count - len(changed)} unchanged totals, {len(rounded_only)} return a net or"
        " VAT that is now rounded to the cent, for example:"
    )
    for t, n in rounded_only[:3]:
        b, a = before["tariffs"][t][n], after["tariffs"][t][n]
        print(
            f"    tariff {t} {n}: net {b['net']} -> {a['net']}, VAT {b['vat']} -> {a['vat']},"
            f" total {b['total']} -> {a['total']}"
        )

    if (HERE / "before").is_dir() and (HERE / "after").is_dir():
        live(sweep, old, rows, changed_rows)


def answer(label: str, name: str) -> dict[str, Any]:
    body: dict[str, Any] = json.loads((HERE / label / f"{name}.json").read_text())
    return body


def run_at(label: str) -> str:
    first = (HERE / label / "live.txt").read_text().splitlines()[0]
    found = re.search(r"\d{4}-\d\d-\d\dT[\d:]+Z", first)
    return found.group(0) if found else "?"


def live_rows() -> list[tuple[int, int, int, int, str]]:
    """The connectors live.sh asks POST /v1/cost/estimate about, from its own list."""
    text = (HERE / "live.sh").read_text()
    start = text.index("CONNECTORS=(")
    block = text[start : text.index("\n)\n", start)]
    return [
        (int(c), int(t), int(k), int(m), label) for c, t, k, m, label in LIVE_ROW.findall(block)
    ]


def amounts_of(body: dict[str, Any]) -> dict[str, Any]:
    """What an estimate answer and the engine must agree on."""
    return {
        "net": body["net"],
        "vat": body["vat"],
        "total": body["total"],
        "breakdown": [
            (line["type"], line["amount"], line["vat_rate"]) for line in body["breakdown"]
        ],
    }


def engine_amounts(
    sweep: types.ModuleType,
    row: dict[str, Any],
    kwh: Decimal,
    minutes: int,
    parked: int,
    estimate: Any = None,
) -> dict[str, Any]:
    """The amounts ``estimate`` (by default the engine of the working tree) gives for
    the tariff of snapshot.json and a session of live.sh."""
    session = sweep.SessionInput(
        kwh=kwh, minutes=minutes, start_at=LIVE_START, parking_minutes=parked
    )
    engine = estimate or sweep.estimate_session_cost
    return amounts_of(sweep._estimate(engine, sweep._tariff(row), session))


def live(
    sweep: types.ModuleType,
    old: types.ModuleType,
    rows: dict[str, dict[str, Any]],
    changed: dict[str, dict[str, Any]],
) -> None:
    print()
    print(
        f"## 4. The dev API before ({run_at('before')}) and after ({run_at('after')}) the fix,"
        " through Caddy (live.sh)"
    )
    print()
    print("### POST /v1/cost/estimate, 10 or 30 kWh from Monday 28/12/2026 12:00")
    engines = {"before": old.estimate_session_cost, "after": sweep.estimate_session_cost}
    checked = dict.fromkeys(engines, 0)
    different: dict[str, list[str]] = {run: [] for run in engines}
    for cid, tid, kwh, minutes, label in live_rows():
        totals = []
        reordered = False
        for parked in (0, 20):
            name = f"estimate-{cid}" + ("-park-20" if parked else "")
            before, after = answer("before", name), answer("after", name)
            for run, answered in (("before", before), ("after", after)):
                for body in (answered, *answered.get("alternatives", [])):
                    want = engine_amounts(
                        sweep,
                        rows[str(body["tariff_id"])],
                        Decimal(kwh),
                        minutes,
                        parked,
                        engines[run],
                    )
                    checked[run] += 1
                    if amounts_of(body) != want:
                        different[run].append(
                            f"{run} {name} tariff {body['tariff_id']}: {amounts_of(body)} vs {want}"
                        )
            if not after.get("multiple_tariffs"):
                totals.append(f"{before['total']} -> {after['total']}")
                continue
            ranges = [f"{b['range_total'][0]}-{b['range_total'][1]}" for b in (before, after)]
            totals.append(
                f"tariff {before['tariff_id']} first, {before['total']} -> tariff"
                f" {after['tariff_id']} first, {after['total']}; all tariffs {ranges[0]} ->"
                f" {ranges[1]}"
            )
            if before["tariff_id"] != after["tariff_id"]:
                reordered = True
        print(f"  connector {cid}, tariff {tid}, {label}; {kwh} kWh in {minutes} min")
        print(f"    {totals[0]}; then parked 20 min: {totals[1]}")
        if reordered:
            print(
                "    The feed listed this connector's tariffs in another order between the two"
                " runs, and the estimate returns the first as its net and total"
                " (tariff-order.txt)."
            )
    for run, engine in (
        ("before", f"the engine of {REV}"),
        ("after", "the engine of the working tree"),
    ):
        print(
            f"  {checked[run]} estimates {run} the fix (alternative tariffs included),"
            f" {len(different[run])} different from {engine} on the tariff of snapshot.json"
        )
        for line in different[run][:10]:
            print(f"    {line}")

    affected: dict[str, list[str]] = {}
    tariffs_of: dict[int, list[str]] = {}
    for t, row in changed.items():
        for station in row["stations"] or []:
            affected.setdefault(station["id"], []).append(t)
            for connector in station["connectors"]:
                tariffs_of.setdefault(connector["id"], []).append(t)
    print()
    print(
        "### POST /v1/stations/rank and POST /v1/handover/plan: the top 20 by C (price plus"
        " time at 20 €/h), and where the stations of the changed tariffs stand"
    )
    same_price = other_price = priced = wrong = 0
    names = sorted(
        p.stem for p in (HERE / "after").glob("*.json") if p.stem.startswith(("rank-", "plan-"))
    )
    for name in names:
        before, after = answer("before", name), answer("after", name)
        vehicle = after["vehicle"]
        car = vehicle.get("name") or " ".join(str(vehicle.get(k, "")) for k in ("make", "model"))
        same = (
            before["stations_considered"] == after["stations_considered"]
            and before["excluded"] == after["excluded"]
        )
        print()
        print(
            f"  {name}, {car.strip()}: {after['stations_considered']} stations considered,"
            f" exclusions {'the same both times' if same else 'DIFFERENT'}"
        )
        for label, body in (("before", before), ("after", after)):
            hits = []
            for option in body["options"]:
                tariffs = affected.get(option["station"]["id"])
                if tariffs is None:
                    continue
                price = option["price"]
                hits.append(
                    f"#{option['rank']} {option['station']['name']} (tariff"
                    f" {', '.join(tariffs)}), {price['high'] if price else '?'} €, C"
                    f" {option['cost_eur']}"
                )
                if label == "after" and price is not None:
                    priced += 1
                    connector_tariffs = tariffs_of.get(option["connector"]["id"], [])
                    totals = [
                        engine_amounts(
                            sweep,
                            rows[t],
                            Decimal(str(option["charge"]["kwh_billed"])),
                            option["charge"]["minutes"],
                            0,
                        )["total"]
                        for t in connector_tariffs
                    ]
                    if len(totals) != price["tariffs"] or (price["low"], price["high"]) != (
                        min(totals, key=Decimal),
                        max(totals, key=Decimal),
                    ):
                        wrong += 1
                        hits[-1] += f" [engine on snapshot.json: {totals}]"
            top = body["options"][0]
            first = f"#1 {top['station']['name']}, C {top['cost_eur']}"
            found = "; ".join(hits) if hits else "none of these stations in the top 20"
            print(f"    {label:<6} {found}. {first}")
        for label, body in (("before", before), ("after", after)):
            text = (body["explanation"] or {}).get("text", {}).get("en")
            print(f"    {label:<6} explanation: {text}")
        then = {
            (o["connector"]["id"], str(o["charge"]["kwh_billed"]), o["charge"]["minutes"]): o
            for o in before["options"]
        }
        for option in after["options"]:
            key = (
                option["connector"]["id"],
                str(option["charge"]["kwh_billed"]),
                option["charge"]["minutes"],
            )
            old = then.get(key)
            if old is None or option["station"]["id"] in affected:
                continue
            if old["price"] == option["price"]:
                same_price += 1
            else:
                other_price += 1
    print()
    print(
        f"  {priced} options at those stations after the fix; {wrong} with a price other than"
        " the engine's on the tariffs of snapshot.json for the same kWh and minutes"
    )
    print(
        f"  Every other option found both times with the same connector, kWh and minutes:"
        f" {same_price} with the same price, {other_price} with another"
    )


if __name__ == "__main__":
    main()
