"""Open EV Data and ``config/vehicles_extra.yaml`` into ``vehicles`` (Φ4-T1, N7, ADR 0022).

Open EV Data was archived on 4/5/2025, so the file is fetched at its last commit and
checked against a pinned SHA-256: a different body is an error, never a new catalogue.
Each car is cleaned by ``normalize_vehicle``. A row the source itself marks pending, a
vehicle that is not a car, or one whose battery or consumption is outside what a car
can be, is skipped with a reason. A field that cannot be trusted is NULL: an on-board
charger above 22 kW is the battery size copied into the field (BMW i5 136 kW, Kia EV9
160 kW), and a curve that does not run from low to high SoC is dropped.

The extra file holds the models the catalogue lacks, each with the URL of an official
brochure. It is checked strictly, since we write it: a bad row stops the import.

``import_vehicles`` writes both in one transaction: every row is upserted by id, and a
row in neither source any more is deleted. Nothing references ``vehicles`` yet; once
``saved_vehicles`` (Φ6) or ``fleet_vehicles`` (Φ11) do, deleting has to give way to
marking (ADR 0022). The worker runs it once on startup; ``make vehicles`` runs it by hand.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_common.settings import get_settings
from ilektron_db.session import driver_connection, make_engine

PIN = "32d7dc59e7b8b7391572ca1e132a1517be9a3b5e"
OPEN_EV_DATA_URL = (
    f"https://raw.githubusercontent.com/KilowattApp/open-ev-data/{PIN}/data/ev-data.json"
)
OPEN_EV_DATA_SHA256 = "c1b6e45bad920b5c99c38b2e2eee0bad079e9080b3f2506f291895e2a1399b66"
USER_AGENT = "IlektronVehicles/1 (+https://github.com/KonstantinosPapadogiannis/ilektron)"
TIMEOUT = httpx.Timeout(30.0)
MAX_BYTES = 8 * 1024 * 1024

DEFAULT_EXTRA_PATH = Path("config/vehicles_extra.yaml")

# What a car's figures can be. Outside these the source has a typo (DS 3 Crossback
# 81.1 kWh/100 km, Artega Karo 7.2) and M2/M3 would compute nonsense from it.
USABLE_KWH_MAX = 250.0
CONSUMPTION_RANGE = (10.0, 40.0)
OBC_KW_MAX = 22.0
YEAR_RANGE = (2000, 2035)

EXTRA_KEYS = frozenset({
    "id", "brand", "model", "variant", "release_year", "usable_kwh", "consumption_kwh_100km",
    "obc_kw", "ac_phases", "ac_ports", "dc_max_kw", "dc_ports", "dc_curve",
    "dc_curve_is_default", "source_url", "notes",
})  # fmt: skip

AC_PORTS = frozenset({"type1", "type2"})
DC_PORTS = frozenset({"ccs", "chademo", "tesla_ccs", "tesla_suc"})


class VehiclesError(ValueError):
    """The download, its checksum or the extra file is wrong; nothing is written."""


class Skip(Exception):
    """``normalize_vehicle`` leaves this entry out, for ``reason``."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class CurvePoint:
    soc: float
    kw: float


@dataclass(frozen=True)
class VehicleRow:
    id: uuid.UUID
    brand: str
    model: str
    variant: str | None
    release_year: int | None
    usable_kwh: float
    consumption_kwh_100km: float
    obc_kw: float | None
    ac_phases: int | None
    ac_ports: tuple[str, ...]
    dc_max_kw: float | None
    dc_ports: tuple[str, ...]
    dc_curve: tuple[CurvePoint, ...] | None
    dc_curve_is_default: bool
    source: str
    source_url: str

    @property
    def label(self) -> str:
        name = " ".join(p for p in (self.brand, self.model, self.variant) if p)
        return f"{name} ({self.release_year})" if self.release_year else name


@dataclass
class ImportReport:
    source_entries: int = 0
    imported: dict[str, int] = field(default_factory=dict)
    deleted: int = 0
    # reason -> labels of the entries left out / of the rows with a field set to NULL
    skipped: dict[str, list[str]] = field(default_factory=dict)
    nulled: dict[str, list[str]] = field(default_factory=dict)

    def counts(self) -> dict[str, Any]:
        return {
            "source_entries": self.source_entries,
            "imported": self.imported,
            "deleted": self.deleted,
            "skipped": {k: len(v) for k, v in sorted(self.skipped.items())},
            "nulled": {k: len(v) for k, v in sorted(self.nulled.items())},
        }


def _text(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def _curve(points: Any, dc_max_kw: float | None) -> tuple[CurvePoint, ...] | None:
    """The curve sorted by SoC, or None if it has fewer than two usable points, repeats
    a SoC, leaves 0-100 % or exceeds the car's own DC maximum."""
    if not isinstance(points, list):
        return None
    out: list[CurvePoint] = []
    for p in points:
        if not isinstance(p, Mapping):
            return None
        soc, kw = _number(p.get("percentage", p.get("soc"))), _number(p.get("power", p.get("kw")))
        if soc is None or kw is None or not 0 <= soc <= 100 or kw <= 0:
            return None
        if dc_max_kw is not None and kw > dc_max_kw:
            return None
        out.append(CurvePoint(soc=soc, kw=kw))
    out.sort(key=lambda c: c.soc)
    if len(out) < 2 or len({c.soc for c in out}) != len(out):
        return None
    return tuple(out)


def normalize_vehicle(
    raw: Mapping[str, Any], *, source_url: str
) -> tuple[VehicleRow, tuple[str, ...]]:
    """One Open EV Data entry as a row, plus the names of the fields set to NULL.

    Raises ``Skip`` for an entry left out.
    """
    if raw.get("vehicle_type") != "car":
        raise Skip("not_a_car")
    if raw.get("status") or raw.get("error"):
        raise Skip("pending_in_source")
    brand, model = _text(raw.get("brand")), _text(raw.get("model"))
    if not brand or not model:
        raise Skip("no_name")
    try:
        vid = uuid.UUID(str(raw.get("id")))
    except ValueError:
        raise Skip("bad_id") from None

    usable = _number(raw.get("usable_battery_size"))
    if usable is None or not 0 < usable <= USABLE_KWH_MAX:
        raise Skip("battery_out_of_range")
    consumption = _number((raw.get("energy_consumption") or {}).get("average_consumption"))
    if consumption is None or not CONSUMPTION_RANGE[0] <= consumption <= CONSUMPTION_RANGE[1]:
        raise Skip("consumption_out_of_range")

    ac: Mapping[str, Any] = raw.get("ac_charger") or {}
    dc: Mapping[str, Any] = raw.get("dc_charger") or {}
    ac_ports = tuple(str(p) for p in ac.get("ports") or [])
    dc_ports = tuple(str(p) for p in dc.get("ports") or [])
    if not set(ac_ports) <= AC_PORTS or not set(dc_ports) <= DC_PORTS:
        raise Skip("unknown_port")

    nulled: list[str] = []
    obc = _number(ac.get("max_power"))
    if obc is not None and not 0 < obc <= OBC_KW_MAX:
        obc = None
        nulled.append("obc_kw")
    phases = ac.get("usable_phases")
    dc_max = _number(dc.get("max_power"))
    if dc_max is not None and dc_max <= 0:
        dc_max = None
    curve = None
    if dc.get("charging_curve"):
        curve = _curve(dc.get("charging_curve"), dc_max)
        if curve is None:
            nulled.append("dc_curve")
    year = raw.get("release_year")

    row = VehicleRow(
        id=vid,
        brand=brand,
        model=model,
        variant=_text(raw.get("variant")),
        release_year=(
            year if isinstance(year, int) and YEAR_RANGE[0] <= year <= YEAR_RANGE[1] else None
        ),
        usable_kwh=usable,
        consumption_kwh_100km=consumption,
        obc_kw=obc,
        ac_phases=phases if phases in (1, 2, 3) else None,
        ac_ports=ac_ports,
        dc_max_kw=dc_max,
        dc_ports=dc_ports,
        dc_curve=curve,
        dc_curve_is_default=bool(dc.get("is_default_charging_curve")) and curve is not None,
        source="open-ev-data",
        source_url=source_url,
    )
    return row, tuple(nulled)


def parse_open_ev_data(
    body: bytes, report: ImportReport, *, source_url: str = OPEN_EV_DATA_URL
) -> list[VehicleRow]:
    doc = json.loads(body)
    entries = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(entries, list):
        raise VehiclesError("Open EV Data: no data array")
    report.source_entries = len(entries)
    rows: dict[uuid.UUID, VehicleRow] = {}
    for raw in entries:
        label = " ".join(str(raw.get(k) or "").strip() for k in ("brand", "model", "variant"))
        try:
            row, nulled = normalize_vehicle(raw, source_url=source_url)
        except Skip as skip:
            report.skipped.setdefault(skip.reason, []).append(" ".join(label.split()))
            continue
        if row.id in rows:
            raise VehiclesError(f"Open EV Data: id {row.id} repeats")
        rows[row.id] = row
        for name in nulled:
            report.nulled.setdefault(name, []).append(row.label)
    return list(rows.values())


def _require(entry: Mapping[str, Any], key: str, where: str) -> Any:
    if entry.get(key) is None:
        raise VehiclesError(f"{where}: {key} is required")
    return entry[key]


def _positive(entry: Mapping[str, Any], key: str, where: str, *, required: bool) -> float | None:
    value = entry.get(key)
    if value is None:
        if required:
            raise VehiclesError(f"{where}: {key} is required")
        return None
    num = _number(value)
    if num is None or num <= 0:
        raise VehiclesError(f"{where}: {key} must be a positive number")
    return num


def _extra_row(entry: Any, index: int, path: Path) -> VehicleRow:
    where = f"{path}: vehicle #{index + 1}"
    if not isinstance(entry, Mapping):
        raise VehiclesError(f"{where} is not a mapping")
    try:
        vid = uuid.UUID(str(_require(entry, "id", where)))
    except ValueError:
        raise VehiclesError(f"{where}: id is not a UUID") from None
    where = f"{path}: vehicle {vid}"
    unknown = set(entry) - EXTRA_KEYS
    if unknown:
        raise VehiclesError(f"{where}: unknown keys {sorted(unknown)}")
    url = str(_require(entry, "source_url", where))
    if not url.startswith("https://"):
        raise VehiclesError(f"{where}: source_url must be an https URL")
    brand, model = _text(entry.get("brand")), _text(entry.get("model"))
    if not brand or not model:
        raise VehiclesError(f"{where}: brand and model are required")

    usable = _positive(entry, "usable_kwh", where, required=True)
    assert usable is not None
    if usable > USABLE_KWH_MAX:
        raise VehiclesError(f"{where}: usable_kwh above {USABLE_KWH_MAX}")
    consumption = _positive(entry, "consumption_kwh_100km", where, required=True)
    assert consumption is not None
    if not CONSUMPTION_RANGE[0] <= consumption <= CONSUMPTION_RANGE[1]:
        raise VehiclesError(f"{where}: consumption_kwh_100km outside {CONSUMPTION_RANGE}")
    obc = _positive(entry, "obc_kw", where, required=False)
    if obc is not None and obc > OBC_KW_MAX:
        raise VehiclesError(f"{where}: obc_kw above {OBC_KW_MAX}")
    phases = entry.get("ac_phases")
    if phases is not None and phases not in (1, 2, 3):
        raise VehiclesError(f"{where}: ac_phases must be 1, 2 or 3")
    ac_ports = tuple(str(p) for p in entry.get("ac_ports") or [])
    dc_ports = tuple(str(p) for p in entry.get("dc_ports") or [])
    if not set(ac_ports) <= AC_PORTS or not set(dc_ports) <= DC_PORTS:
        raise VehiclesError(f"{where}: unknown port in {ac_ports + dc_ports}")
    dc_max = _positive(entry, "dc_max_kw", where, required=False)
    curve = None
    if entry.get("dc_curve") is not None:
        curve = _curve(entry["dc_curve"], dc_max)
        if curve is None:
            raise VehiclesError(f"{where}: dc_curve is not a valid curve")
    year = entry.get("release_year")
    if year is not None and not (isinstance(year, int) and YEAR_RANGE[0] <= year <= YEAR_RANGE[1]):
        raise VehiclesError(f"{where}: release_year out of range")

    return VehicleRow(
        id=vid,
        brand=brand,
        model=model,
        variant=_text(entry.get("variant")),
        release_year=year,
        usable_kwh=usable,
        consumption_kwh_100km=consumption,
        obc_kw=obc,
        ac_phases=phases,
        ac_ports=ac_ports,
        dc_max_kw=dc_max,
        dc_ports=dc_ports,
        dc_curve=curve,
        dc_curve_is_default=bool(entry.get("dc_curve_is_default", False)) and curve is not None,
        source="extra",
        source_url=url,
    )


def load_extra_vehicles(path: Path = DEFAULT_EXTRA_PATH) -> list[VehicleRow]:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = doc.get("vehicles") or []
    if not isinstance(entries, list):
        raise VehiclesError(f"{path}: vehicles must be a list")
    rows = [_extra_row(e, i, path) for i, e in enumerate(entries)]
    if len({r.id for r in rows}) != len(rows):
        raise VehiclesError(f"{path}: an id repeats")
    return rows


async def fetch_open_ev_data(
    client: httpx.AsyncClient,
    *,
    url: str = OPEN_EV_DATA_URL,
    sha256: str = OPEN_EV_DATA_SHA256,
) -> bytes:
    response = await client.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    if response.status_code != 200:
        raise VehiclesError(f"Open EV Data: HTTP {response.status_code}")
    body = response.content
    if len(body) > MAX_BYTES:
        raise VehiclesError(f"Open EV Data: {len(body)} bytes, more than {MAX_BYTES}")
    digest = hashlib.sha256(body).hexdigest()
    if digest != sha256:
        raise VehiclesError(f"Open EV Data: sha256 {digest}, expected {sha256}")
    return body


UPSERT = """
INSERT INTO vehicles (id, brand, model, variant, release_year, usable_kwh,
    consumption_kwh_100km, obc_kw, ac_phases, ac_ports, dc_max_kw, dc_ports, dc_curve,
    dc_curve_is_default, source, source_url)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13::jsonb, $14, $15, $16)
ON CONFLICT (id) DO UPDATE SET
    brand = EXCLUDED.brand, model = EXCLUDED.model, variant = EXCLUDED.variant,
    release_year = EXCLUDED.release_year, usable_kwh = EXCLUDED.usable_kwh,
    consumption_kwh_100km = EXCLUDED.consumption_kwh_100km, obc_kw = EXCLUDED.obc_kw,
    ac_phases = EXCLUDED.ac_phases, ac_ports = EXCLUDED.ac_ports,
    dc_max_kw = EXCLUDED.dc_max_kw, dc_ports = EXCLUDED.dc_ports,
    dc_curve = EXCLUDED.dc_curve, dc_curve_is_default = EXCLUDED.dc_curve_is_default,
    source = EXCLUDED.source, source_url = EXCLUDED.source_url
"""


def _record(row: VehicleRow) -> tuple[Any, ...]:
    curve = None if row.dc_curve is None else json.dumps([asdict(c) for c in row.dc_curve])
    return (
        row.id,
        row.brand,
        row.model,
        row.variant,
        row.release_year,
        row.usable_kwh,
        row.consumption_kwh_100km,
        row.obc_kw,
        row.ac_phases,
        list(row.ac_ports),
        row.dc_max_kw,
        list(row.dc_ports),
        curve,
        row.dc_curve_is_default,
        row.source,
        row.source_url,
    )


async def write_vehicles(engine: AsyncEngine, rows: Sequence[VehicleRow]) -> int:
    """Upsert ``rows`` and delete every other vehicle, in one transaction. Returns the
    number deleted."""
    async with driver_connection(engine) as conn, conn.transaction():
        # Two imports at once (a restart during a manual run) take turns.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext('vehicles_import'))")
        await conn.executemany(UPSERT, [_record(r) for r in rows])
        status: str = await conn.execute(
            "DELETE FROM vehicles WHERE NOT (id = ANY($1::uuid[]))", [r.id for r in rows]
        )
    return int(status.split()[-1])


async def import_vehicles(
    engine: AsyncEngine,
    client: httpx.AsyncClient,
    *,
    extra_path: Path = DEFAULT_EXTRA_PATH,
    url: str = OPEN_EV_DATA_URL,
    sha256: str = OPEN_EV_DATA_SHA256,
) -> ImportReport:
    """Fetch, check and clean the catalogue, load the extra file, and write both."""
    report = ImportReport()
    extra = load_extra_vehicles(extra_path)
    body = await fetch_open_ev_data(client, url=url, sha256=sha256)
    rows = parse_open_ev_data(body, report, source_url=url)
    clash = {r.id for r in rows} & {r.id for r in extra}
    if clash:
        raise VehiclesError(f"{extra_path}: ids already in Open EV Data: {sorted(map(str, clash))}")
    report.imported = {"open-ev-data": len(rows), "extra": len(extra)}
    report.deleted = await write_vehicles(engine, [*rows, *extra])
    return report


async def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ilektron_worker.vehicles_import")
    parser.add_argument(
        "--details", action="store_true", help="list the skipped and nulled vehicles too"
    )
    args = parser.parse_args(argv)
    settings = get_settings()
    engine = make_engine(settings)
    try:
        async with httpx.AsyncClient() as client:
            report = await import_vehicles(
                engine, client, extra_path=settings.config_dir / "vehicles_extra.yaml"
            )
    except VehiclesError as exc:
        print(json.dumps({"outcome": "failed", "error": str(exc)}, ensure_ascii=False))
        return 1
    finally:
        await engine.dispose()
    out: dict[str, Any] = {"outcome": "ok", "pin": PIN, **report.counts()}
    if args.details:
        out["skipped_vehicles"] = report.skipped
        out["nulled_vehicles"] = report.nulled
    print(json.dumps(out, ensure_ascii=False, indent=2 if args.details else None))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
