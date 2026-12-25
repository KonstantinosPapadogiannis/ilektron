"""``config/position_doubts.yaml`` into ``data_quality_issues`` (decision 3 of Φ5-T1,
ADR 0033).

Each entry is a station whose position or address, as its operator states it in the
MYFAH feed, was checked by hand and found wrong. The file keeps the values the feed gave
on the day of the check; the doubt holds while the feed still gives them. A point that
moves by more than ``TOLERANCE_M``, or an address or town that changes beyond spaces and
case, means the operator changed the record, so the doubt ends by itself and the entry is
logged to be checked again.

``reconcile_position_doubts`` writes the doubts that hold as open issues (``position_doubt``,
a warning; ``address_doubt``, a note) and resolves every open one that no longer holds or
that the file no longer names, in one transaction. The worker runs it after every static
sync, the only sync that changes a location's point or address. The file is checked
strictly, since we write it: a bad entry stops the worker at startup.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.models.quality import ADDRESS_DOUBT, POSITION_DOUBT
from ilektron_db.session import driver_connection

log = logging.getLogger(__name__)

DEFAULT_PATH = Path("config/position_doubts.yaml")
SOURCE = "config/position_doubts.yaml"

Kind = Literal["position", "address"]
# The issue kind and severity each doubt is written as. A wrong point sends a driver to
# the wrong place, so it is a warning; a wrong address next to a right point is a note.
ISSUES: dict[str, tuple[str, str]] = {
    "position": (POSITION_DOUBT, "warning"),
    "address": (ADDRESS_DOUBT, "info"),
}
KEYS = frozenset(
    {"id", "kind", "name_in_feed", "checked", "lat", "lon", "address", "city", "reason", "evidence"}
)
# Greece, as the planner bounds it (ADR 0025).
LAT_RANGE = (34.0, 42.0)
LON_RANGE = (19.0, 30.0)
# The feed gives six decimals (about 0.1 m); a metre is far more than rounding and far
# less than any real move of a pin.
TOLERANCE_M = 1.0

NotHeld = Literal["point_changed", "address_changed", "location_missing"]


class PositionDoubtsError(ValueError):
    """An entry is missing a field, has a bad value, or repeats a station id."""


@dataclass(frozen=True, slots=True)
class PositionDoubt:
    location_id: str
    kind: Kind
    name_in_feed: str
    checked: date
    lat: float
    lon: float
    # As the feed wrote them on the day of the check, spaces included.
    address: str
    city: str
    reason: str
    evidence: str


def _text(entry: dict[str, Any], key: str, where: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PositionDoubtsError(f"{where}: {key} must be a non-empty string")
    return value.strip()


def _feed_text(entry: dict[str, Any], key: str, where: str) -> str:
    """A value copied from the feed: kept exactly as written."""
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PositionDoubtsError(f"{where}: {key} must be a non-empty string")
    return value


def _degrees(entry: dict[str, Any], key: str, bounds: tuple[float, float], where: str) -> float:
    value = entry.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise PositionDoubtsError(f"{where}: {key} must be a number")
    low, high = bounds
    if not low <= value <= high:
        raise PositionDoubtsError(f"{where}: {key} {value} is outside Greece ({low}-{high})")
    return float(value)


def _doubt(entry: Any, index: int, path: Path) -> PositionDoubt:
    where = f"{path}: entry {index + 1}"
    if not isinstance(entry, dict):
        raise PositionDoubtsError(f"{where}: must be a mapping")
    unknown = set(entry) - KEYS
    if unknown:
        raise PositionDoubtsError(f"{where}: unknown keys {sorted(map(str, unknown))}")
    location_id = _text(entry, "id", where)
    where = f"{path}: {location_id}"
    kind = _text(entry, "kind", where)
    if kind not in ISSUES:
        raise PositionDoubtsError(f"{where}: kind {kind!r} is not one of {sorted(ISSUES)}")
    checked = entry.get("checked")
    # YAML reads 2026-12-25 as a date; a time of day would read as a datetime.
    if not isinstance(checked, date) or isinstance(checked, datetime):
        raise PositionDoubtsError(f"{where}: checked must be a date, as 2026-12-25")
    return PositionDoubt(
        location_id=location_id,
        kind="position" if kind == "position" else "address",
        name_in_feed=_text(entry, "name_in_feed", where),
        checked=checked,
        lat=_degrees(entry, "lat", LAT_RANGE, where),
        lon=_degrees(entry, "lon", LON_RANGE, where),
        address=_feed_text(entry, "address", where),
        city=_feed_text(entry, "city", where),
        reason=_text(entry, "reason", where),
        evidence=_text(entry, "evidence", where),
    )


def load_position_doubts(path: Path = DEFAULT_PATH) -> tuple[PositionDoubt, ...]:
    """The entries in file order. No entries is a valid list: every doubt was cleared."""
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    if doc is None:
        return ()
    if not isinstance(doc, dict) or set(doc) != {"position_doubts"}:
        raise PositionDoubtsError(f"{path}: must be a mapping with only a position_doubts list")
    entries = doc["position_doubts"]
    if not isinstance(entries, list):
        raise PositionDoubtsError(f"{path}: position_doubts must be a list")
    doubts = tuple(_doubt(entry, i, path) for i, entry in enumerate(entries))
    ids = [d.location_id for d in doubts]
    repeated = sorted({i for i in ids if ids.count(i) > 1})
    if repeated:
        raise PositionDoubtsError(f"{path}: station ids repeat: {repeated}")
    return doubts


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def why_not_held(
    doubt: PositionDoubt, *, address: str | None, city: str | None, metres: float | None
) -> NotHeld | None:
    """None while the feed still gives the checked values, else what changed.

    ``metres`` is the distance from the checked point to the point the database holds;
    all three are None when the database holds no such station."""
    if address is None or city is None or metres is None:
        return "location_missing"
    if metres > TOLERANCE_M:
        return "point_changed"
    if not (_same(address, doubt.address) and _same(city, doubt.city)):
        return "address_changed"
    return None


STATE_SQL = """
SELECT d.id, l.address, l.city,
       ST_Distance(l.geom, ST_SetSRID(ST_MakePoint(d.lon, d.lat), 4326)::geography) AS metres
FROM unnest($1::text[], $2::float8[], $3::float8[]) AS d(id, lat, lon)
LEFT JOIN locations l ON l.id = d.id AND l.removed_at IS NULL
"""

OPEN_SQL = """
INSERT INTO data_quality_issues (
    kind, severity, entity_type, entity_id, details, first_seen_at, last_seen_at
) VALUES ($1, $2, 'location', $3, $4::jsonb, $5, $5)
ON CONFLICT (kind, entity_type, entity_id) WHERE resolved_at IS NULL DO UPDATE SET
    severity = EXCLUDED.severity, details = EXCLUDED.details,
    last_seen_at = EXCLUDED.last_seen_at
RETURNING (xmax = 0) AS inserted
"""

OPEN_ISSUES_SQL = """
SELECT id, kind, entity_id FROM data_quality_issues
WHERE resolved_at IS NULL AND entity_type = 'location' AND kind = ANY($1::text[])
FOR UPDATE
"""

CLOSE_SQL = """
UPDATE data_quality_issues
SET resolved_at = $2, details = details || jsonb_build_object('resolved_because', $3::text)
WHERE id = $1
"""


def _details(doubt: PositionDoubt) -> str:
    return json.dumps(
        {
            "source": SOURCE,
            "checked": doubt.checked.isoformat(),
            "name_in_feed": doubt.name_in_feed,
            "reason": doubt.reason,
            "evidence": doubt.evidence,
            "checked_values": {
                "lat": doubt.lat,
                "lon": doubt.lon,
                "address": doubt.address,
                "city": doubt.city,
            },
        },
        ensure_ascii=False,
    )


async def reconcile_position_doubts(
    engine: AsyncEngine, doubts: Sequence[PositionDoubt], *, now: datetime | None = None
) -> dict[str, int]:
    """Open an issue for every doubt that holds and resolve every other open one, in one
    transaction. Returns how many held, were opened, were closed and did not hold."""
    at = now or datetime.now(UTC)
    kinds = [kind for kind, _ in ISSUES.values()]
    by_key = {(ISSUES[d.kind][0], d.location_id): d for d in doubts}
    opened = 0
    held: set[tuple[str, str]] = set()
    not_held: dict[tuple[str, str], NotHeld] = {}
    async with driver_connection(engine) as conn, conn.transaction():
        # A static sync never overlaps itself, but a manual run could: the two take turns.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext('position_doubts'))")
        rows = await conn.fetch(
            STATE_SQL,
            [d.location_id for d in doubts],
            [d.lat for d in doubts],
            [d.lon for d in doubts],
        )
        state = {r["id"]: r for r in rows}
        for key, doubt in by_key.items():
            row = state[doubt.location_id]
            why = why_not_held(
                doubt, address=row["address"], city=row["city"], metres=row["metres"]
            )
            if why is not None:
                not_held[key] = why
                continue
            held.add(key)
            kind, severity = key[0], ISSUES[doubt.kind][1]
            inserted: bool = await conn.fetchval(
                OPEN_SQL, kind, severity, doubt.location_id, _details(doubt), at
            )
            opened += int(inserted)
        closed = 0
        for issue in await conn.fetch(OPEN_ISSUES_SQL, kinds):
            key = (issue["kind"], issue["entity_id"])
            if key in held:
                continue
            because = not_held.get(key, "removed_from_list")
            await conn.execute(CLOSE_SQL, issue["id"], at, because)
            closed += 1
            log.info(
                "position doubt resolved",
                extra={"location_id": key[1], "kind": key[0], "because": because},
            )
    for (kind, location_id), why in not_held.items():
        # Every run, until the entry is checked again and taken off the list or updated.
        log.warning(
            "position doubt no longer holds: check the entry in the list again",
            extra={"location_id": location_id, "kind": kind, "because": why},
        )
    return {"held": len(held), "opened": opened, "closed": closed, "not_held": len(not_held)}
