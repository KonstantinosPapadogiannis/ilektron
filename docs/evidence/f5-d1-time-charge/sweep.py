"""Decision 1 of Φ5: price every tariff of snapshot.json with the engine in the working tree.

Run from the repository root, once on the code before the fix and once after it:

    uv run python docs/evidence/f5-d1-time-charge/sweep.py before
    uv run python docs/evidence/f5-d1-time-charge/sweep.py after

Each run writes <label>.json next to this script: for every tariff and every fixed session
below, the estimate exactly as POST /v1/cost/estimate builds it (currency, type, elements,
and min_price/max_price taken from the stored raw tariff). The sessions start on Monday
28/12/2026, Athens time, so no run depends on the day it happens.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ilektron_api.domain.tariffs.engine import estimate_session_cost
from ilektron_api.domain.tariffs.model import SessionInput

HERE = Path(__file__).resolve().parent
ATHENS = ZoneInfo("Europe/Athens")

# name: (kWh, minutes charging, start hour, start minute, minutes parked after charging)
SESSIONS: dict[str, tuple[int, int, int, int, int]] = {
    "ac-60": (10, 60, 12, 0, 0),
    "ac-180": (30, 180, 9, 0, 0),
    "dc-30": (30, 30, 12, 0, 0),
    "dc-30-park-20": (30, 30, 12, 0, 20),
    "night-60": (20, 60, 23, 30, 0),
    "small-15": (2, 15, 12, 0, 0),
}


def _tariff(row: dict[str, Any]) -> dict[str, Any]:
    tariff: dict[str, Any] = {
        "currency": row["currency"],
        "type": row["type"],
        "elements": row["elements"],
    }
    for key in ("min_price", "max_price"):
        if row.get(key) is not None:
            tariff[key] = row[key]
    return tariff


def _text(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


Estimator = Callable[[dict[str, Any], SessionInput], Any]


def sessions() -> dict[str, SessionInput]:
    return {
        name: SessionInput(
            kwh=Decimal(kwh),
            minutes=minutes,
            start_at=datetime(2026, 12, 28, hour, minute, tzinfo=ATHENS),
            parking_minutes=parking,
        )
        for name, (kwh, minutes, hour, minute, parking) in SESSIONS.items()
    }


def sweep(estimate: Estimator = estimate_session_cost) -> dict[str, dict[str, dict[str, Any]]]:
    """Every tariff of snapshot.json priced over every session by ``estimate``, by tariff
    id and session name. compare.py runs it again on the engine before the fix."""
    snapshot = json.loads((HERE / "snapshot.json").read_text())
    runs = sessions()
    return {
        str(row["id"]): {
            name: _estimate(estimate, _tariff(row), session) for name, session in runs.items()
        }
        for row in snapshot["tariffs"]
    }


def main(label: str) -> None:
    snapshot = json.loads((HERE / "snapshot.json").read_text())
    runs = sessions()
    out: dict[str, Any] = {
        "label": label,
        "snapshot_at": snapshot["snapshot_at"],
        "sessions": {
            name: {
                "kwh": kwh,
                "minutes": minutes,
                "start_at": runs[name].start_at.isoformat(),
                "parking_minutes": parking,
            }
            for name, (kwh, minutes, _, _, parking) in SESSIONS.items()
        },
        "tariffs": sweep(),
    }
    (HERE / f"{label}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{label}.json: {len(out['tariffs'])} tariffs x {len(runs)} sessions")


def _estimate(estimate: Estimator, tariff: dict[str, Any], session: SessionInput) -> dict[str, Any]:
    e = estimate(tariff, session)
    return {
        "net": _text(e.net),
        "vat": _text(e.vat),
        "total": _text(e.total),
        "vat_declared": e.vat_declared,
        "price_capped": e.price_capped,
        "breakdown": [
            {"type": c.type, "amount": _text(c.amount), "vat_rate": _text(c.vat_rate)}
            for c in e.breakdown
        ],
    }


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("before", "after"):
        sys.exit("usage: sweep.py before|after")
    main(sys.argv[1])
