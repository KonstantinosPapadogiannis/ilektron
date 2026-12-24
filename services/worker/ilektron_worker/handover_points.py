"""``config/handover_points.yaml`` into ``handover_points`` (Φ4-T2, plan §2.3 gap 11,
ADR 0025).

Each point is where a car is handed over: an airport's passenger terminal, a port, a
station, a city spot. Its coordinate is an OpenStreetMap element, named in ``source``;
none is typed in by hand. The file is checked strictly, since we write it: a bad row
stops the load and the table keeps its last good rows.

``write_handover_points`` writes them in one transaction: every point is upserted by slug
with its place in the file, and a point that is no longer in the file is deleted. The
worker runs it once on startup; ``make handover-points`` runs it by hand.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_common.settings import get_settings
from ilektron_db.session import driver_connection, make_engine

DEFAULT_PATH = Path("config/handover_points.yaml")

KINDS = frozenset({"airport", "port", "rail", "city"})
KEYS = frozenset({"slug", "name_el", "name_en", "kind", "lat", "lon", "source", "notes"})
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Greece, Gavdos to Evros and Othonoi to Strongyli, as the planner bounds it (ADR 0025).
LAT_RANGE = (34.0, 42.0)
LON_RANGE = (19.0, 30.0)


class HandoverPointsError(ValueError):
    """A point is missing a field, has a bad value, or repeats a slug."""


@dataclass(frozen=True, slots=True)
class HandoverPointRow:
    slug: str
    name_el: str
    name_en: str
    kind: str
    lat: float
    lon: float
    source: str


def _text(entry: dict[str, Any], key: str, where: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise HandoverPointsError(f"{where}: {key} must be a non-empty string")
    return value.strip()


def _degrees(entry: dict[str, Any], key: str, bounds: tuple[float, float], where: str) -> float:
    value = entry.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise HandoverPointsError(f"{where}: {key} must be a number")
    low, high = bounds
    if not low <= value <= high:
        raise HandoverPointsError(f"{where}: {key} {value} is outside Greece ({low}-{high})")
    return float(value)


def _row(entry: Any, index: int, path: Path) -> HandoverPointRow:
    where = f"{path}: point {index + 1}"
    if not isinstance(entry, dict):
        raise HandoverPointsError(f"{where}: must be a mapping")
    unknown = set(entry) - KEYS
    if unknown:
        raise HandoverPointsError(f"{where}: unknown keys {sorted(map(str, unknown))}")
    slug = _text(entry, "slug", where)
    if not SLUG.fullmatch(slug):
        raise HandoverPointsError(f"{where}: slug {slug!r} must be lower-case words and dashes")
    where = f"{path}: {slug}"
    kind = _text(entry, "kind", where)
    if kind not in KINDS:
        raise HandoverPointsError(f"{where}: kind {kind!r} is not one of {sorted(KINDS)}")
    source = _text(entry, "source", where)
    if not source.startswith("https://"):
        raise HandoverPointsError(f"{where}: source must be an https URL")
    return HandoverPointRow(
        slug=slug,
        name_el=_text(entry, "name_el", where),
        name_en=_text(entry, "name_en", where),
        kind=kind,
        lat=_degrees(entry, "lat", LAT_RANGE, where),
        lon=_degrees(entry, "lon", LON_RANGE, where),
        source=source,
    )


def load_handover_points(path: Path = DEFAULT_PATH) -> list[HandoverPointRow]:
    """The points in file order, which is the order the API lists them in."""
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or set(doc) != {"points"}:
        raise HandoverPointsError(f"{path}: must be a mapping with only a points list")
    entries = doc["points"]
    # The writer deletes every point the file does not name, so no points would empty the
    # board: a file that names none is a mistake, and the table keeps its rows.
    if not isinstance(entries, list) or not entries:
        raise HandoverPointsError(f"{path}: points must be a list of at least one point")
    rows = [_row(entry, i, path) for i, entry in enumerate(entries)]
    slugs = [r.slug for r in rows]
    repeated = sorted({s for s in slugs if slugs.count(s) > 1})
    if repeated:
        raise HandoverPointsError(f"{path}: slugs repeat: {repeated}")
    return rows


UPSERT = """
INSERT INTO handover_points (slug, position, name_el, name_en, kind, geom, source)
VALUES ($1, $2, $3, $4, $5, ST_SetSRID(ST_MakePoint($7, $6), 4326)::geography, $8)
ON CONFLICT (slug) DO UPDATE SET
    position = EXCLUDED.position, name_el = EXCLUDED.name_el, name_en = EXCLUDED.name_en,
    kind = EXCLUDED.kind, geom = EXCLUDED.geom, source = EXCLUDED.source
"""


async def write_handover_points(engine: AsyncEngine, rows: Sequence[HandoverPointRow]) -> int:
    """Upsert ``rows`` in their order and delete every other point, in one transaction.
    Returns the number deleted."""
    records = [
        (r.slug, i, r.name_el, r.name_en, r.kind, r.lat, r.lon, r.source)
        for i, r in enumerate(rows)
    ]
    async with driver_connection(engine) as conn, conn.transaction():
        # A restart during a manual run: the two take turns.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext('handover_points'))")
        await conn.executemany(UPSERT, records)
        status: str = await conn.execute(
            "DELETE FROM handover_points WHERE NOT (slug = ANY($1::text[]))",
            [r.slug for r in rows],
        )
    return int(status.split()[-1])


async def _main(argv: Sequence[str] | None = None, *, engine: AsyncEngine | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ilektron_worker.handover_points")
    parser.add_argument(
        "--path", type=Path, help="the file to load (default: the config directory's own)"
    )
    args = parser.parse_args(argv)
    settings = get_settings()
    path: Path = args.path or settings.config_dir / "handover_points.yaml"
    own = engine is None
    eng = make_engine(settings) if engine is None else engine
    try:
        rows = load_handover_points(path)
        deleted = await write_handover_points(eng, rows)
    except HandoverPointsError as exc:
        print(json.dumps({"outcome": "failed", "error": str(exc)}, ensure_ascii=False))
        return 1
    finally:
        if own:
            await eng.dispose()
    print(json.dumps({"outcome": "ok", "written": len(rows), "deleted": deleted}))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
