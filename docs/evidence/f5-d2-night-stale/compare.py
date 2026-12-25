"""Decision 2 of Φ5 (the N1 night rule, ADR 0031): the stale rule before and after, on one input.

    python3 docs/evidence/f5-d2-night-stale/compare.py > docs/evidence/f5-d2-night-stale/compare.txt

Reads snapshot.json (snapshot.sh) and runs both versions of ``is_stale`` on it, taken from
git so the comparison does not depend on the working tree: the old one at 5163a92 (no
operator is stale after 23:00 and before 07:00) and the new one at cfcd013 (ADR 0031).

Staleness is per operator and an operator's EVSEs all sit on its own locations, so an
operator's AVAILABLE EVSEs are hidden from the summary, and its stations with an AVAILABLE
EVSE from ``?status=available``, exactly when the rule calls that operator stale. For each
instant it prints the totals, then every operator the rule hides that has an AVAILABLE EVSE.
"never changed" is an operator without any status change since the collector started
(last_change_at is null).

If <label>/ from live.sh exists next to snapshot.json, the snapshot's live part is checked
against what the API served: the summary's effective counts, the stations of
``?status=available`` and the BLINK network page.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import types
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ATHENS = ZoneInfo("Europe/Athens")
STALENESS = "packages/py-common/ilektron_common/staleness.py"
OLD, NEW = "5163a92", "cfcd013"


def load(rev: str) -> types.ModuleType:
    source = subprocess.run(  # noqa: S603 (fixed argv; rev is one of the two constants)
        ["git", "-C", str(REPO), "show", f"{rev}:{STALENESS}"],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    module = types.ModuleType(f"staleness_{rev}")
    exec(compile(source, f"{rev}:{STALENESS}", "exec"), module.__dict__)  # noqa: S102
    return module


def ts(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def local(value: datetime | None) -> str:
    return "never" if value is None else value.astimezone(ATHENS).strftime("%d/%m %H:%M")


def evaluate(rows: list[dict], at: datetime, old, new) -> dict:
    """Totals and per-operator lines for one instant."""
    out = Counter()
    lines = []
    effective = Counter()
    for r in rows:
        lc = ts(r["last_change_at"])
        evses, stations = r["evses"], r["stations"]
        avail, avail_st = evses.get("AVAILABLE", 0), stations.get("AVAILABLE", 0)
        o, n = old.is_stale(lc, at), new.is_stale(lc, at)
        out["evses"] += sum(evses.values())
        out["available"] += avail
        out["available_stations"] += avail_st
        for status, count in evses.items():
            effective[status if not n else "UNKNOWN"] += count
        if o:
            out["hidden_old"] += avail
            out["hidden_stations_old"] += avail_st
        if n:
            out["hidden_new"] += avail
            out["hidden_stations_new"] += avail_st
            kind = "never" if lc is None else "quiet"
            out[f"hidden_new_{kind}"] += avail
            out[f"hidden_stations_new_{kind}"] += avail_st
            out[f"operators_new_{kind}"] += 1
        if (o or n) and avail:
            lines.append((avail, r, lc, avail_st, o, n))
    lines.sort(key=lambda x: (-x[0], x[1]["operator"]))
    return {"totals": out, "lines": lines, "effective": effective}


def report(title: str, at: datetime, result: dict) -> None:
    t = result["totals"]
    print(f"## {title}  ({at.astimezone(ATHENS):%a %d/%m %H:%M} Athens, {at:%H:%M}Z)")
    print(
        f"  visible EVSEs {t['evses']} | AVAILABLE by the feed {t['available']} EVSEs on"
        f" {t['available_stations']} stations"
    )
    for rule in ("old", "new"):
        evses, stations = t[f"hidden_{rule}"], t[f"hidden_stations_{rule}"]
        print(
            f"  hidden, {rule} rule: {evses} AVAILABLE EVSEs, {stations} stations"
            f"  ->  summary AVAILABLE {t['available'] - evses},"
            f" ?status=available {t['available_stations'] - stations} stations"
        )
    print(
        f"    of which never changed: {t['hidden_new_never']} EVSEs,"
        f" {t['hidden_stations_new_never']} stations ({t['operators_new_never']} operators);"
        f" changed but quiet:"
        f" {t['hidden_new_quiet']} EVSEs, {t['hidden_stations_new_quiet']} stations"
        f" ({t['operators_new_quiet']} operators)"
    )
    if result["lines"]:
        head = f"  {'operator':<34} {'party':<7} {'last change':>11} {'AVAIL':>6} {'stns':>5}"
        print(f"{head}  old  new")
        for avail, r, lc, st, o, n in result["lines"]:
            print(
                f"  {r['operator'][:34]:<34} {r['party']:<7} {local(lc):>11} {avail:>6} {st:>5}"
                f"  {'hide' if o else '-':<4} {'hide' if n else '-'}"
            )
    print()


def check_live(snapshot: dict, result: dict, label: str) -> None:
    folder = HERE / label
    if not (folder / "summary.json").exists():
        return
    summary = json.loads((folder / "summary.json").read_text())
    available = json.loads((folder / "available.json").read_text())
    blink = json.loads((folder / "networks-blink.json").read_text())
    t = result["totals"]
    expected_effective = {k: v for k, v in result["effective"].items() if v}
    served_effective = summary["evses_by_effective_status"]
    blink_rows = [r for r in snapshot["now"] if r["party"] == "GR-BLK"]
    blink_evses = sum(sum(r["evses"].values()) for r in blink_rows)
    print(f"## the snapshot against what the API served ({label}/)")
    checks = [
        ("summary total_evses", t["evses"], summary["total_evses"]),
        ("summary evses_by_effective_status", expected_effective, served_effective),
        (
            "?status=available stations",
            t["available_stations"] - t["hidden_stations_new"],
            available["stations"],
        ),
        (
            "?status=available AVAILABLE EVSEs",
            t["available"] - t["hidden_new"],
            available["evses_effective_available"],
        ),
        ("/v1/networks/blink evse_count", blink_evses, blink["evse_count"]),
    ]
    for name, want, got in checks:
        print(f"  {name}: snapshot {want} | API {got} | {'same' if want == got else 'DIFFERENT'}")
    print()


def main() -> None:
    snapshot = json.loads((HERE / "snapshot.json").read_text())
    old, new = load(OLD), load(NEW)
    print(f"# The N1 rule before ({OLD}) and after ({NEW}), on snapshot.json")
    print(f"snapshot taken {snapshot['snapshot_at']} ({local(ts(snapshot['snapshot_at']))} Athens)")
    ev = snapshot["status_events"]
    print(f"status_events: {ev['rows']} rows, {local(ts(ev['first']))} to {local(ts(ev['last']))}")
    for g in snapshot["collector_gaps"]:
        print(
            f"collector hole: last read {local(ts(g['last_read_before']))}, next"
            f" {local(ts(g['first_read_after']))}, {g['failed_inside']} failed attempts in"
            f" between, the last at {local(ts(g['last_attempt_inside']))}"
        )
    hb = snapshot["heartbeats_now"]
    same = sum(h["last_change_at"] == h["rebuilt"] for h in hb)
    print(
        f"rebuilt last_change_at at snapshot time = operator_heartbeats.last_change_at for"
        f" {same} of {len(hb)} operators"
    )
    print()

    rebuilt_now = None
    for instant in snapshot["instants"]:
        at = ts(instant["at"])
        result = evaluate(instant["operators"], at, old, new)
        if instant["label"] == "now":
            rebuilt_now = (at, instant["operators"])
            continue
        report(f"rebuilt from status_events, {instant['label']}", at, result)

    at = ts(snapshot["snapshot_at"])
    live = evaluate(snapshot["now"], at, old, new)
    report("the live tables at snapshot time", at, live)

    if rebuilt_now is not None:

        def key(rows: list[dict]) -> set[tuple]:
            return {
                (r["operator_id"], r["last_change_at"], json.dumps(r["evses"], sort_keys=True))
                for r in rows
            }

        print(
            "## the rebuild at",
            f"{rebuilt_now[0]:%H:%M}Z against the live tables:",
            "same operators, last changes and EVSE counts"
            if key(rebuilt_now[1]) == key(snapshot["now"])
            else "DIFFERENT",
        )
        print()

    for label in sys.argv[1:] or ["day", "night"]:
        check_live(snapshot, live, label)


if __name__ == "__main__":
    # One final newline, as the repo's end-of-file hook keeps every file.
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        main()
    sys.stdout.write(buffer.getvalue().rstrip("\n") + "\n")
