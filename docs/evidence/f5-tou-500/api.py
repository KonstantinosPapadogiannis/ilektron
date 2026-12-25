"""The day/night tariff through the API over HTTP, on a throwaway database.

Usage, from the repo root (``make up`` running): ``uv run python
docs/evidence/f5-tou-500/api.py before|after``. Writes ``<label>/tou.txt`` and
``<label>/tou.json``.

The live registry has no tariff with a time-of-day restriction, and the day/night
tariff of the brief (features.md §M1) must not enter the dev database ``ilektron``. So
the script recreates its own ``ilektron_tou_test`` on the stack's Postgres (the
``_test`` suffix is the only kind ``recreate_database`` accepts), migrates it with the
real Alembic scripts, seeds the tariff on stations with the zones of the cases, and
serves ``create_app`` -- the factory the dev container runs, with the same problem+json
handlers -- with uvicorn on a free local port. Requests are real HTTP through httpx.
The unhandled-error log line is caught to name the exception behind a 500; no
traceback is written.
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
import uvicorn

from ilektron_api.main import create_app
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import alembic, recreate_database

HERE = Path(__file__).resolve().parent
DATABASE = "ilektron_tou_test"
REDIS_URL = "redis://127.0.0.1:6389/14"
NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)

DAY_NIGHT = [
    {
        "price_components": [{"type": "ENERGY", "price": "0.40", "vat": "6"}],
        "restrictions": {"start_time": "07:00", "end_time": "23:00"},
    },
    {
        "price_components": [{"type": "ENERGY", "price": "0.30", "vat": "6"}],
        "restrictions": {"start_time": "23:00", "end_time": "07:00"},
    },
]

# (location id, its time_zone column)
STATIONS = [
    ("GR-TOU-ATHENS", "Europe/Athens"),
    ("GR-TOU-SOFIA", "Europe/Sofia"),
    ("GR-TOU-NULL", None),
    ("GR-TOU-UNKNOWN", "Mars/Olympus"),
    ("GR-TOU-LONDON", "Europe/London"),
]

# (station, start_at as the client sends it, expected total, why)
CASES = [
    ("GR-TOU-ATHENS", "2026-12-17T22:30:00+02:00", "7.42", "Athens offset, winter"),
    ("GR-TOU-ATHENS", "2026-12-17T20:30:00Z", "7.42", "UTC; 8.48 if read as 20:30"),
    ("GR-TOU-ATHENS", "2027-07-15T19:30:00Z", "7.42", "UTC, summer (UTC+3)"),
    ("GR-TOU-ATHENS", "2026-12-17T22:30:00", "7.42", "naive: station wall time"),
    ("GR-TOU-SOFIA", "2026-12-17T20:30:00Z", "7.42", "registry zone Europe/Sofia"),
    ("GR-TOU-NULL", "2026-12-17T20:30:00Z", "7.42", "time_zone NULL: Athens"),
    ("GR-TOU-UNKNOWN", "2026-12-17T20:30:00Z", "7.42", "unknown zone: Athens"),
    ("GR-TOU-LONDON", "2026-12-17T20:30:00Z", "8.48", "London: 20:30, all day rate"),
]


class _Caught(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.errors: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if record.exc_info and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            self.errors.append(f"{type(exc).__name__}: {exc}")


async def _seed(settings: Settings) -> dict[str, int]:
    engine = make_engine(settings)
    connectors: dict[str, int] = {}
    try:
        async with driver_connection(engine) as conn:
            operator_id = await conn.fetchval(
                "INSERT INTO operators (country_code, party_id, name_raw)"
                " VALUES ('GR', 'TOU', 'Evidence') RETURNING id"
            )
            tariff_id = await conn.fetchval(
                "INSERT INTO tariffs (content_hash, currency, type, elements, raw)"
                " VALUES ('tou-evidence', 'EUR', 'AD_HOC_PAYMENT', $1, $2) RETURNING id",
                json.dumps(DAY_NIGHT),
                json.dumps({"currency": "EUR", "type": "AD_HOC_PAYMENT", "elements": DAY_NIGHT}),
            )
            for location_id, time_zone in STATIONS:
                await conn.execute(
                    """
                    INSERT INTO locations (
                        id, country_code, party_id, operator_id, name, address, city,
                        postal_code, country, geom, publish, is_test, last_updated, time_zone
                    ) VALUES (
                        $1, 'GR', 'TOU', $2, 'Evidence', 'Evidence 1', 'Evidence', '00000',
                        'GRC', ST_SetSRID(ST_MakePoint(23.73, 37.98), 4326)::geography,
                        true, false, $3, $4
                    )
                    """,
                    location_id,
                    operator_id,
                    NOW,
                    time_zone,
                )
                evse_id = await conn.fetchval(
                    "INSERT INTO evses (location_id, ocpi_uid, status, status_since,"
                    " last_updated) VALUES ($1, 'EVSE1', 'AVAILABLE', $2, $2) RETURNING id",
                    location_id,
                    NOW,
                )
                connector_id = await conn.fetchval(
                    """
                    INSERT INTO connectors (
                        evse_id, ocpi_id, standard, format, power_type, max_voltage,
                        max_amperage, kw, last_updated
                    ) VALUES ($1, '1', 'IEC_62196_T2_COMBO', 'SOCKET', 'DC', 500, 300, 50.0, $2)
                    RETURNING id
                    """,
                    evse_id,
                    NOW,
                )
                await conn.execute(
                    "INSERT INTO connector_tariffs (connector_id, position, tariff_id)"
                    " VALUES ($1, 0, $2)",
                    connector_id,
                    tariff_id,
                )
                connectors[location_id] = connector_id
    finally:
        await engine.dispose()
    return connectors


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def main(label: str) -> None:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=DATABASE, redis_url=REDIS_URL, _env_file=None
    )
    await recreate_database(settings)
    alembic(settings, "upgrade", "head")
    connectors = await _seed(settings)

    config = uvicorn.Config(
        create_app(settings),
        host="127.0.0.1",
        port=_free_port(),
        log_level="critical",
        access_log=False,
    )
    # After the app and uvicorn have set up their logging, so the handler stays.
    caught = _Caught()
    errors_log = logging.getLogger("ilektron_api.errors")
    errors_log.addHandler(caught)
    errors_log.propagate = False  # the app's JSON log line would carry the traceback
    server = uvicorn.Server(config)
    serving = asyncio.create_task(server.serve())
    while not server.started:  # noqa: ASYNC110 -- uvicorn offers a flag, not an event
        await asyncio.sleep(0.05)
    base = f"http://127.0.0.1:{server.config.port}"

    out = HERE / label
    out.mkdir(exist_ok=True)
    lines = [
        f"POST /v1/cost/estimate over HTTP ({label} the fix); database {DATABASE}, not ilektron",
        "tariff: 0.40 EUR/kWh 07:00-23:00, 0.30 EUR/kWh 23:00-07:00, VAT 6 %; kwh=20, minutes=60",
        "",
        f"{'station zone':<14} {'start_at':<26} {'HTTP':>4}  {'total':>14}  "
        f"{'expected':>8}  case / error",
    ]
    records = []
    async with httpx.AsyncClient(base_url=base, trust_env=False) as client:
        for location_id, start_at, expected, why in CASES:
            before = len(caught.errors)
            request = {
                "connector_id": connectors[location_id],
                "kwh": "20",
                "minutes": 60,
                "start_at": start_at,
            }
            r = await client.post("/v1/cost/estimate", json=request)
            body = r.json()
            error = caught.errors[before] if len(caught.errors) > before else None
            zone = dict(STATIONS)[location_id]
            total = body.get("total") or body.get("code", "-")
            ok = "ok" if total == expected else "WRONG"
            note = f"{why}; logged {error}" if error else why
            lines.append(
                f"{zone or 'NULL':<14} {start_at:<26} {r.status_code:>4}  {total:>14}  "
                f"{expected:>8}  {ok if r.status_code == 200 else '--'} {note}"
            )
            records.append(
                {
                    "station_time_zone": zone,
                    "request": request,
                    "status": r.status_code,
                    "content_type": r.headers.get("content-type"),
                    "body": body,
                    "expected_total": expected,
                    "logged_error": error,
                }
            )
    server.should_exit = True
    await serving

    (out / "tou.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "tou.json").write_text(
        json.dumps(records, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("before", "after"):
        raise SystemExit("usage: api.py before|after")
    asyncio.run(main(sys.argv[1]))
