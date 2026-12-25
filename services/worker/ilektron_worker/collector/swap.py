"""Load a parsed MYFAH feed into the database in one transaction (ADR 0006, plan Φ1).

Both feeds go the same way: copy the file into temp staging tables, check it, then
apply it with set-based statements and write one ``sync_runs`` row, all in a single
transaction. If anything fails the transaction rolls back, the last good data stays as
it was, and a ``failed`` run is recorded in a transaction of its own.

- Static (full locations): upsert operators, locations, EVSEs and connectors; whatever
  is no longer in the file gets ``removed_at``, and loses it if it comes back. A
  location that failed validation (``RecordError``) is left exactly as it was, so a bad
  record never removes good data.
- Dynamic (status and tariffs): applied to known, not removed ``(location_id, uid)``
  pairs only. Locations, EVSEs and connectors the static file does not have are counted
  in ``sync_runs.counts`` and never created. Tariffs are stored by content hash. Each
  EVSE status transition becomes a ``status_events`` row and moves its operator's
  ``operator_heartbeats.last_change_at`` (Φ1-T4); conditional GET lives in ``fetch.py``.

A file whose valid locations are fewer than 90 % of the active ones is ``rejected``:
nothing but the run row is written.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.brands import BrandRule, resolve_brand
from ilektron_worker.ocpi.models import DynamicLocation, StaticLocation, Tariff
from ilektron_worker.ocpi.parse import FeedKind, ParsedFeed

Outcome = Literal["ok", "not_modified", "rejected", "failed"]

# Reject a file whose valid locations drop by more than this share of the active ones.
MAX_LOCATION_DROP = Decimal("0.10")
# One swap at a time: static and dynamic both write evses and connector_tariffs.
SWAP_LOCK_KEY = 0x11E4_0001
MAX_ERROR_CHARS = 500


@dataclass(frozen=True)
class FetchInfo:
    """What the HTTP fetch knew about the file (filled by the collector, Φ1-T3)."""

    http_status: int | None = None
    etag: str | None = None
    last_modified: datetime | None = None
    bytes: int | None = None


@dataclass(frozen=True)
class SwapResult:
    run_id: int
    outcome: Outcome
    counts: dict[str, int] = field(default_factory=dict)
    error: str | None = None


class SwapRejected(Exception):
    """The file was read but must not replace the current data."""

    def __init__(self, message: str, counts: dict[str, int]) -> None:
        super().__init__(message)
        self.counts = counts


def _error_text(exc: BaseException) -> str:
    # Type and message only: no input values, no connection details.
    return f"{type(exc).__name__}: {exc}"[:MAX_ERROR_CHARS]


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


async def _reserve_run(conn: Any, kind: FeedKind, started_at: datetime) -> int:
    """Insert a placeholder ``sync_runs`` row and return its id, so ``status_events``
    written during ``apply`` has a real row to reference from the start (the non-null
    columns get throwaway values that ``_record_run`` always overwrites before the
    transaction commits; the FK is ``NOT DEFERRABLE``, so the row must exist first)."""
    run_id: int = await conn.fetchval(
        "INSERT INTO sync_runs (feed, started_at, finished_at, outcome, duration_ms)"
        " VALUES ($1, $2, $2, 'failed', 0) RETURNING id",
        kind,
        started_at,
    )
    return run_id


async def _record_run(
    conn: Any,
    kind: FeedKind,
    outcome: str,
    *,
    run_id: int,
    started_at: datetime,
    started: float,
    fetch: FetchInfo,
    counts: dict[str, int],
    error: str | None = None,
) -> int:
    await conn.execute(
        """
        UPDATE sync_runs SET feed = $2, started_at = $3, finished_at = $4, outcome = $5,
               http_status = $6, etag = $7, last_modified = $8, bytes = $9, counts = $10::jsonb,
               duration_ms = $11, error = $12
        WHERE id = $1
        """,
        run_id,
        kind,
        started_at,
        datetime.now(UTC),
        outcome,
        fetch.http_status,
        fetch.etag,
        fetch.last_modified,
        fetch.bytes,
        _json(counts),
        round((time.perf_counter() - started) * 1000),
        error,
    )
    return run_id


async def record_failed_run(
    engine: AsyncEngine,
    kind: FeedKind,
    error: BaseException,
    *,
    started_at: datetime,
    fetch: FetchInfo | None = None,
    started: float | None = None,
) -> int:
    """A run that never reached the swap (fetch or ``FeedError``) still gets its row."""
    async with driver_connection(engine) as conn, conn.transaction():
        return await _record_run(
            conn,
            kind,
            "failed",
            run_id=await _reserve_run(conn, kind, started_at),
            started_at=started_at,
            started=started if started is not None else time.perf_counter(),
            fetch=fetch or FetchInfo(),
            counts={},
            error=_error_text(error),
        )


async def record_not_modified_run(
    engine: AsyncEngine,
    kind: FeedKind,
    *,
    started_at: datetime,
    fetch: FetchInfo,
    started: float | None = None,
) -> int:
    """A ``304``: the file has not changed, so nothing but this row is written."""
    async with driver_connection(engine) as conn, conn.transaction():
        return await _record_run(
            conn,
            kind,
            "not_modified",
            run_id=await _reserve_run(conn, kind, started_at),
            started_at=started_at,
            started=started if started is not None else time.perf_counter(),
            fetch=fetch,
            counts={},
        )


async def _check_drop(conn: Any, valid: int, counts: dict[str, int]) -> None:
    active: int = await conn.fetchval("SELECT count(*) FROM locations WHERE removed_at IS NULL")
    counts["active_locations_before"] = active
    if active and Decimal(valid) < Decimal(active) * (1 - MAX_LOCATION_DROP):
        raise SwapRejected(
            f"{valid} valid locations against {active} active: drop over {MAX_LOCATION_DROP:.0%}",
            counts,
        )


async def _swap(
    engine: AsyncEngine,
    kind: FeedKind,
    feed: ParsedFeed[Any],
    apply: Any,
    *,
    started_at: datetime | None,
    fetch: FetchInfo | None,
) -> SwapResult:
    started = time.perf_counter()
    started_at = started_at or datetime.now(UTC)
    fetch = fetch or FetchInfo()
    counts: dict[str, int] = {
        "received": feed.received,
        "valid": len(feed.locations),
        "record_errors": len(feed.errors),
    }
    try:
        async with driver_connection(engine) as conn:
            try:
                async with conn.transaction():
                    await conn.execute("SELECT pg_advisory_xact_lock($1)", SWAP_LOCK_KEY)
                    run_id = await _reserve_run(conn, kind, started_at)
                    await _check_drop(conn, len(feed.locations), counts)
                    await apply(conn, feed, counts, started_at, run_id)
                    await _record_run(
                        conn,
                        kind,
                        "ok",
                        run_id=run_id,
                        started_at=started_at,
                        started=started,
                        fetch=fetch,
                        counts=counts,
                    )
                return SwapResult(run_id, "ok", counts)
            except SwapRejected as exc:
                async with conn.transaction():
                    run_id = await _record_run(
                        conn,
                        kind,
                        "rejected",
                        run_id=await _reserve_run(conn, kind, started_at),
                        started_at=started_at,
                        started=started,
                        fetch=fetch,
                        counts=exc.counts,
                        error=str(exc),
                    )
                return SwapResult(run_id, "rejected", exc.counts, str(exc))
    except Exception as exc:  # the data transaction has rolled back; keep a trace of why
        error = _error_text(exc)
        run_id = await record_failed_run(
            engine, kind, exc, started_at=started_at, fetch=fetch, started=started
        )
        return SwapResult(run_id, "failed", counts, error)


# --- static ---------------------------------------------------------------------------

STAGE_STATIC = """
CREATE TEMP TABLE stg_locations (
    id text PRIMARY KEY, country_code text, party_id text, operator_name text,
    operator_website text, operator_logo_url text, suboperator_name text, owner_name text,
    brand_slug text, name text, address text, city text, postal_code text, country text,
    lat numeric, lon numeric, parking_type text, facilities text[], directions text,
    time_zone text, twentyfourseven boolean, opening_times text, publish boolean,
    last_updated timestamptz
) ON COMMIT DROP;
CREATE TEMP TABLE stg_evses (
    location_id text, uid text, evse_id text, status text, capabilities text[],
    parking_restrictions text[], floor_level text, physical_reference text,
    last_updated timestamptz, PRIMARY KEY (location_id, uid)
) ON COMMIT DROP;
CREATE TEMP TABLE stg_connectors (
    location_id text, uid text, ocpi_id text, standard text, format text, power_type text,
    max_voltage bigint, max_amperage bigint, max_electric_power bigint,
    terms_and_conditions text, last_updated timestamptz,
    PRIMARY KEY (location_id, uid, ocpi_id)
) ON COMMIT DROP;
"""

LOCATION_COLUMNS = (
    "id", "country_code", "party_id", "operator_name", "operator_website",
    "operator_logo_url", "suboperator_name", "owner_name", "brand_slug", "name",
    "address", "city", "postal_code", "country", "lat", "lon", "parking_type",
    "facilities", "directions", "time_zone", "twentyfourseven", "opening_times",
    "publish", "last_updated",
)  # fmt: skip
EVSE_COLUMNS = (
    "location_id", "uid", "evse_id", "status", "capabilities", "parking_restrictions",
    "floor_level", "physical_reference", "last_updated",
)  # fmt: skip
CONNECTOR_COLUMNS = (
    "location_id", "uid", "ocpi_id", "standard", "format", "power_type", "max_voltage",
    "max_amperage", "max_electric_power", "terms_and_conditions", "last_updated",
)  # fmt: skip


def _static_rows(
    locations: Sequence[StaticLocation],
    brand_rules: tuple[BrandRule, ...],
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    locs: list[tuple[Any, ...]] = []
    evses: list[tuple[Any, ...]] = []
    connectors: list[tuple[Any, ...]] = []
    for loc in locations:
        op = loc.operator
        sub = loc.suboperator
        hours = loc.opening_times
        brand = resolve_brand(
            brand_rules,
            party_id=loc.party_id,
            name_raw=op.name if op else None,
            suboperator_name=sub.name if sub else None,
        )
        # An "unnamed" rule only documents a nameless operator (plan §1.1); it is never
        # a real brands row, so a location matching it stays brand_id = NULL.
        brand_slug = brand.slug if brand and not brand.unnamed else None
        locs.append((
            loc.id, loc.country_code, loc.party_id,
            op.name if op else None, op.website if op else None,
            op.logo.url if op and op.logo else None,
            sub.name if sub else None,
            loc.owner.name if loc.owner else None,
            brand_slug,
            loc.name, loc.address, loc.city, loc.postal_code, loc.country,
            loc.coordinates.latitude, loc.coordinates.longitude, loc.parking_type,
            list(loc.facilities), _json([d.model_dump(mode="json") for d in loc.directions]),
            loc.time_zone, hours.twentyfourseven if hours else None,
            _json(hours.model_dump(mode="json")) if hours else None,
            loc.publish, loc.last_updated,
        ))  # fmt: skip
        for evse in loc.evses:
            evses.append((
                loc.id, evse.uid, evse.evse_id, evse.status.value, list(evse.capabilities),
                list(evse.parking_restrictions), evse.floor_level, evse.physical_reference,
                evse.last_updated,
            ))  # fmt: skip
            for c in evse.connectors:
                connectors.append((
                    loc.id, evse.uid, c.id, c.standard, c.format.value, c.power_type.value,
                    c.max_voltage, c.max_amperage, c.max_electric_power,
                    c.terms_and_conditions, c.last_updated,
                ))  # fmt: skip
    return locs, evses, connectors


async def _apply_static(
    conn: Any,
    feed: ParsedFeed[StaticLocation],
    counts: dict[str, int],
    now: datetime,
    test_ids: Iterable[str],
    brand_rules: tuple[BrandRule, ...],
) -> None:
    locs, evses, connectors = _static_rows(feed.locations, brand_rules)
    await conn.execute(STAGE_STATIC)
    await conn.copy_records_to_table("stg_locations", records=locs, columns=LOCATION_COLUMNS)
    await conn.copy_records_to_table("stg_evses", records=evses, columns=EVSE_COLUMNS)
    await conn.copy_records_to_table(
        "stg_connectors", records=connectors, columns=CONNECTOR_COLUMNS
    )
    # Locations that failed validation keep their current rows and children untouched.
    held = sorted({e.location_id for e in feed.errors if e.location_id})
    tests = sorted(set(test_ids))

    named_brands = [r for r in brand_rules if not r.unnamed]
    counts["brands_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO brands AS b (slug, display_name, source)
            SELECT slug, display_name, source
            FROM unnest($1::text[], $2::text[], $3::text[]) AS r(slug, display_name, source)
            ON CONFLICT (slug) DO UPDATE SET display_name = excluded.display_name,
                                            source = excluded.source
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        [r.slug for r in named_brands],
        [r.display_name for r in named_brands],
        [r.source for r in named_brands],
    )

    counts["operators_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO operators AS o (country_code, party_id, name_raw, website, logo_url,
                                        first_seen_at, last_seen_at)
            SELECT DISTINCT ON (country_code, party_id, operator_name)
                   country_code, party_id, operator_name, operator_website,
                   operator_logo_url, $1, $1
            FROM stg_locations
            ORDER BY country_code, party_id, operator_name, operator_website NULLS LAST
            ON CONFLICT ON CONSTRAINT uq_operators_party_name DO UPDATE
               SET website = excluded.website, logo_url = excluded.logo_url,
                   last_seen_at = excluded.last_seen_at
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        now,
    )
    counts["locations_restored"] = await conn.fetchval(
        "SELECT count(*) FROM locations l JOIN stg_locations s USING (id)"
        " WHERE l.removed_at IS NOT NULL"
    )
    counts["locations_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO locations AS l (
                id, country_code, party_id, operator_id, suboperator_name, owner_name,
                brand_id, name, address, city, postal_code, country, geom, parking_type,
                facilities, directions, time_zone, twentyfourseven, opening_times, publish,
                is_test, last_updated, first_seen_at, last_seen_at, removed_at)
            SELECT s.id, s.country_code, s.party_id, o.id, s.suboperator_name, s.owner_name,
                   b.id, s.name, s.address, s.city, s.postal_code, s.country,
                   ST_SetSRID(ST_MakePoint(s.lon, s.lat), 4326)::geography, s.parking_type,
                   s.facilities, s.directions::jsonb, s.time_zone, s.twentyfourseven,
                   s.opening_times::jsonb, s.publish, s.id = ANY($2::text[]),
                   s.last_updated, $1, $1, NULL
            FROM stg_locations s
            JOIN operators o ON o.country_code = s.country_code AND o.party_id = s.party_id
                            AND o.name_raw IS NOT DISTINCT FROM s.operator_name
            LEFT JOIN brands b ON b.slug = s.brand_slug
            ON CONFLICT (id) DO UPDATE SET
                country_code = excluded.country_code, party_id = excluded.party_id,
                operator_id = excluded.operator_id,
                suboperator_name = excluded.suboperator_name,
                owner_name = excluded.owner_name, brand_id = excluded.brand_id,
                name = excluded.name,
                address = excluded.address, city = excluded.city,
                postal_code = excluded.postal_code, country = excluded.country,
                geom = excluded.geom, parking_type = excluded.parking_type,
                facilities = excluded.facilities, directions = excluded.directions,
                time_zone = excluded.time_zone, twentyfourseven = excluded.twentyfourseven,
                opening_times = excluded.opening_times, publish = excluded.publish,
                last_updated = excluded.last_updated, last_seen_at = excluded.last_seen_at,
                removed_at = NULL
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        now,
        tests,
    )
    # The exclusions file may have changed since a location was first stored.
    await conn.execute(
        "UPDATE locations SET is_test = (id = ANY($1::text[]))"
        " WHERE is_test IS DISTINCT FROM (id = ANY($1::text[]))",
        tests,
    )
    counts["locations_removed"] = _rowcount(
        await conn.execute(
            """
            UPDATE locations l SET removed_at = $1
            WHERE l.removed_at IS NULL AND l.id <> ALL($2::text[])
              AND NOT EXISTS (SELECT 1 FROM stg_locations s WHERE s.id = l.id)
            """,
            now,
            held,
        )
    )

    counts["evses_restored"] = await conn.fetchval(
        "SELECT count(*) FROM evses e JOIN stg_evses s"
        " ON s.location_id = e.location_id AND s.uid = e.ocpi_uid WHERE e.removed_at IS NOT NULL"
    )
    # Status and last_updated belong to the dynamic file; the static one only seeds them.
    counts["evses_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO evses AS e (
                location_id, ocpi_uid, ocpi_evse_id, status, status_since, last_updated,
                capabilities, parking_restrictions, floor_level, physical_reference,
                first_seen_at, removed_at)
            SELECT location_id, uid, evse_id, status, last_updated, last_updated,
                   capabilities, parking_restrictions, floor_level, physical_reference,
                   $1, NULL
            FROM stg_evses
            ON CONFLICT ON CONSTRAINT uq_evses_location_uid DO UPDATE SET
                ocpi_evse_id = excluded.ocpi_evse_id, capabilities = excluded.capabilities,
                parking_restrictions = excluded.parking_restrictions,
                floor_level = excluded.floor_level,
                physical_reference = excluded.physical_reference, removed_at = NULL
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        now,
    )
    counts["evses_removed"] = _rowcount(
        await conn.execute(
            """
            UPDATE evses e SET removed_at = $1
            WHERE e.removed_at IS NULL AND e.location_id <> ALL($2::text[])
              AND NOT EXISTS (SELECT 1 FROM stg_evses s
                              WHERE s.location_id = e.location_id AND s.uid = e.ocpi_uid)
            """,
            now,
            held,
        )
    )

    counts["connectors_restored"] = await conn.fetchval(
        """
        SELECT count(*) FROM connectors c
        JOIN evses e ON e.id = c.evse_id
        JOIN stg_connectors s ON s.location_id = e.location_id AND s.uid = e.ocpi_uid
                             AND s.ocpi_id = c.ocpi_id
        WHERE c.removed_at IS NOT NULL
        """
    )
    counts["connectors_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO connectors AS c (
                evse_id, ocpi_id, standard, format, power_type, max_voltage, max_amperage,
                max_electric_power, kw, terms_and_conditions, last_updated, first_seen_at,
                removed_at)
            SELECT e.id, s.ocpi_id, s.standard, s.format, s.power_type, s.max_voltage,
                   s.max_amperage, s.max_electric_power,
                   round(s.max_electric_power / 1000.0, 1), s.terms_and_conditions,
                   s.last_updated, $1, NULL
            FROM stg_connectors s
            JOIN evses e ON e.location_id = s.location_id AND e.ocpi_uid = s.uid
            ON CONFLICT ON CONSTRAINT uq_connectors_evse_ocpi_id DO UPDATE SET
                standard = excluded.standard, format = excluded.format,
                power_type = excluded.power_type, max_voltage = excluded.max_voltage,
                max_amperage = excluded.max_amperage,
                max_electric_power = excluded.max_electric_power, kw = excluded.kw,
                terms_and_conditions = excluded.terms_and_conditions,
                last_updated = excluded.last_updated, removed_at = NULL
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        now,
    )
    counts["connectors_removed"] = _rowcount(
        await conn.execute(
            """
            UPDATE connectors c SET removed_at = $1
            FROM evses e
            WHERE e.id = c.evse_id AND c.removed_at IS NULL
              AND e.location_id <> ALL($2::text[])
              AND NOT EXISTS (SELECT 1 FROM stg_connectors s
                              WHERE s.location_id = e.location_id AND s.uid = e.ocpi_uid
                                AND s.ocpi_id = c.ocpi_id)
            """,
            now,
            held,
        )
    )
    counts["locations_held"] = len(held)
    counts["evses"] = len(evses)
    counts["connectors"] = len(connectors)


async def swap_static(
    engine: AsyncEngine,
    feed: ParsedFeed[StaticLocation],
    *,
    test_location_ids: Iterable[str] = (),
    brand_rules: tuple[BrandRule, ...] = (),
    started_at: datetime | None = None,
    fetch: FetchInfo | None = None,
) -> SwapResult:
    tests = frozenset(test_location_ids)

    async def apply(conn: Any, f: Any, counts: dict[str, int], now: datetime, run_id: int) -> None:
        await _apply_static(conn, f, counts, now, tests, brand_rules)

    return await _swap(engine, "static", feed, apply, started_at=started_at, fetch=fetch)


# --- dynamic --------------------------------------------------------------------------

STAGE_DYNAMIC = """
CREATE TEMP TABLE stg_dyn_evses (
    location_id text, uid text, status text, last_updated timestamptz,
    PRIMARY KEY (location_id, uid)
) ON COMMIT DROP;
CREATE TEMP TABLE stg_dyn_connectors (
    location_id text, uid text, ocpi_id text, PRIMARY KEY (location_id, uid, ocpi_id)
) ON COMMIT DROP;
CREATE TEMP TABLE stg_dyn_links (
    location_id text, uid text, ocpi_id text, position smallint, content_hash text,
    PRIMARY KEY (location_id, uid, ocpi_id, position)
) ON COMMIT DROP;
CREATE TEMP TABLE stg_tariffs (
    content_hash text PRIMARY KEY, currency text, type text, elements text, raw text
) ON COMMIT DROP;
CREATE TEMP TABLE stg_tariff_components (
    content_hash text, element_index smallint, component_index smallint, type text,
    price numeric, vat numeric, step_size integer,
    PRIMARY KEY (content_hash, element_index, component_index)
) ON COMMIT DROP;
"""


def _tariff_rows(
    tariff: Tariff, content_hash: str
) -> tuple[tuple[Any, ...], list[tuple[Any, ...]]]:
    dumped = tariff.model_dump(mode="json")
    row = (content_hash, tariff.currency, tariff.type, _json(dumped["elements"]), _json(tariff.raw))
    components = [
        (content_hash, ei, ci, p.type.value, p.price, p.vat, p.step_size)
        for ei, element in enumerate(tariff.elements)
        for ci, p in enumerate(element.price_components)
    ]
    return row, components


async def _apply_dynamic(
    conn: Any, feed: ParsedFeed[DynamicLocation], counts: dict[str, int], now: datetime, run_id: int
) -> None:
    evses: list[tuple[Any, ...]] = []
    connectors: list[tuple[Any, ...]] = []
    links: list[tuple[Any, ...]] = []
    tariffs: dict[str, tuple[Any, ...]] = {}
    components: list[tuple[Any, ...]] = []
    counts["tariff_links_duplicates"] = 0
    for loc in feed.locations:
        for evse in loc.evses:
            evses.append((loc.id, evse.uid, evse.status.value, evse.last_updated))
            for c in evse.connectors:
                connectors.append((loc.id, evse.uid, c.id))
                # A connector links a tariff once, at positions 0, 1, ... in the order the
                # feed first lists them: ZAP Taxi Club lists one tariff twice (ADR 0032).
                linked: set[str] = set()
                for tariff in c.tariffs:
                    digest = tariff.content_hash
                    if digest in linked:
                        counts["tariff_links_duplicates"] += 1
                        continue
                    links.append((loc.id, evse.uid, c.id, len(linked), digest))
                    linked.add(digest)
                    if digest not in tariffs:
                        tariffs[digest], parts = _tariff_rows(tariff, digest)
                        components.extend(parts)

    await conn.execute(STAGE_DYNAMIC)
    await conn.copy_records_to_table(
        "stg_dyn_evses", records=evses, columns=("location_id", "uid", "status", "last_updated")
    )
    await conn.copy_records_to_table(
        "stg_dyn_connectors", records=connectors, columns=("location_id", "uid", "ocpi_id")
    )
    await conn.copy_records_to_table(
        "stg_dyn_links",
        records=links,
        columns=("location_id", "uid", "ocpi_id", "position", "content_hash"),
    )
    await conn.copy_records_to_table(
        "stg_tariffs",
        records=list(tariffs.values()),
        columns=("content_hash", "currency", "type", "elements", "raw"),
    )
    await conn.copy_records_to_table(
        "stg_tariff_components",
        records=components,
        columns=(
            "content_hash", "element_index", "component_index", "type", "price", "vat",
            "step_size",
        ),
    )  # fmt: skip

    # Known means present in the static data and not removed. Nothing else is created.
    counts["locations_unknown"] = await conn.fetchval(
        "SELECT count(*) FROM unnest($1::text[]) AS f(id) WHERE NOT EXISTS"
        " (SELECT 1 FROM locations l WHERE l.id = f.id AND l.removed_at IS NULL)",
        [loc.id for loc in feed.locations],
    )
    await conn.execute(
        """
        CREATE TEMP TABLE known_evses ON COMMIT DROP AS
        SELECT e.id, s.status, s.last_updated
        FROM stg_dyn_evses s
        JOIN evses e ON e.location_id = s.location_id AND e.ocpi_uid = s.uid
        WHERE e.removed_at IS NULL;
        CREATE TEMP TABLE known_connectors ON COMMIT DROP AS
        SELECT c.id, s.location_id, s.uid, s.ocpi_id
        FROM stg_dyn_connectors s
        JOIN evses e ON e.location_id = s.location_id AND e.ocpi_uid = s.uid
                    AND e.removed_at IS NULL
        JOIN connectors c ON c.evse_id = e.id AND c.ocpi_id = s.ocpi_id
                         AND c.removed_at IS NULL;
        """
    )
    known_evses: int = await conn.fetchval("SELECT count(*) FROM known_evses")
    known_connectors: int = await conn.fetchval("SELECT count(*) FROM known_connectors")
    counts["evses"] = len(evses)
    counts["evses_known"] = known_evses
    counts["evses_unknown"] = len(evses) - known_evses
    counts["connectors"] = len(connectors)
    counts["connectors_known"] = known_connectors
    counts["connectors_unknown"] = len(connectors) - known_connectors

    # status_since moves only on a transition; each one also becomes a status_events
    # row and moves its operator's heartbeat (stale rule, decision N1).
    await conn.execute(
        """
        CREATE TEMP TABLE transitions ON COMMIT DROP AS
        SELECT e.id AS evse_id, e.status AS previous_status, k.status, k.last_updated,
               l.operator_id
        FROM known_evses k JOIN evses e ON e.id = k.id JOIN locations l ON l.id = e.location_id
        WHERE e.status IS DISTINCT FROM k.status
        """
    )
    counts["status_changes"] = await conn.fetchval("SELECT count(*) FROM transitions")
    await conn.execute(
        """
        INSERT INTO status_events (evse_id, observed_at, status, previous_status,
                                   source_last_updated, sync_run_id)
        SELECT evse_id, $1, status, previous_status, last_updated, $2 FROM transitions
        """,
        now,
        run_id,
    )
    await conn.execute(
        """
        UPDATE evses e SET
            status = k.status,
            status_since = CASE WHEN e.status IS DISTINCT FROM k.status
                                THEN k.last_updated ELSE e.status_since END,
            last_updated = k.last_updated,
            status_seen_at = $1
        FROM known_evses k
        WHERE e.id = k.id
        """,
        now,
    )
    await conn.execute(
        """
        WITH operators_seen AS (
            SELECT DISTINCT l.operator_id FROM known_evses k
            JOIN evses e ON e.id = k.id JOIN locations l ON l.id = e.location_id
        ), changed AS (
            SELECT operator_id, max(last_updated) AS last_change_at FROM transitions
            GROUP BY operator_id
        )
        INSERT INTO operator_heartbeats (operator_id, last_change_at, checked_at)
        SELECT o.operator_id, c.last_change_at, $1 FROM operators_seen o
        LEFT JOIN changed c USING (operator_id)
        ON CONFLICT (operator_id) DO UPDATE SET
            last_change_at = coalesce(excluded.last_change_at, operator_heartbeats.last_change_at),
            checked_at = excluded.checked_at
        """,
        now,
    )

    counts["tariffs"] = len(tariffs)
    counts["tariffs_new"] = await conn.fetchval(
        """
        WITH up AS (
            INSERT INTO tariffs AS t (content_hash, currency, type, elements, raw,
                                      first_seen_at, last_seen_at)
            SELECT content_hash, currency, type, elements::jsonb, raw::jsonb, $1, $1
            FROM stg_tariffs
            ON CONFLICT (content_hash) DO UPDATE SET last_seen_at = excluded.last_seen_at
            RETURNING xmax = 0 AS inserted
        )
        SELECT count(*) FILTER (WHERE inserted) FROM up
        """,
        now,
    )
    await conn.execute(
        """
        INSERT INTO tariff_price_components (tariff_id, element_index, component_index, type,
                                             price, vat, step_size)
        SELECT t.id, s.element_index, s.component_index, s.type, s.price, s.vat, s.step_size
        FROM stg_tariff_components s JOIN tariffs t USING (content_hash)
        ON CONFLICT DO NOTHING
        """
    )
    await conn.execute(
        """
        CREATE TEMP TABLE wanted_links ON COMMIT DROP AS
        SELECT k.id AS connector_id, s.position, t.id AS tariff_id
        FROM stg_dyn_links s
        JOIN known_connectors k ON k.location_id = s.location_id AND k.uid = s.uid
                               AND k.ocpi_id = s.ocpi_id
        JOIN tariffs t ON t.content_hash = s.content_hash
        """
    )
    # Only connectors in this file are touched; one listed without tariffs loses its links.
    counts["tariff_links_removed"] = _rowcount(
        await conn.execute(
            """
            DELETE FROM connector_tariffs ct
            USING known_connectors k
            WHERE ct.connector_id = k.id
              AND NOT EXISTS (SELECT 1 FROM wanted_links w
                              WHERE w.connector_id = ct.connector_id
                                AND w.position = ct.position AND w.tariff_id = ct.tariff_id)
            """
        )
    )
    counts["tariff_links_added"] = _rowcount(
        await conn.execute(
            """
            INSERT INTO connector_tariffs (connector_id, position, tariff_id)
            SELECT connector_id, position, tariff_id FROM wanted_links
            ON CONFLICT DO NOTHING
            """
        )
    )
    counts["tariff_links"] = await conn.fetchval("SELECT count(*) FROM wanted_links")


async def swap_dynamic(
    engine: AsyncEngine,
    feed: ParsedFeed[DynamicLocation],
    *,
    started_at: datetime | None = None,
    fetch: FetchInfo | None = None,
) -> SwapResult:
    return await _swap(engine, "dynamic", feed, _apply_dynamic, started_at=started_at, fetch=fetch)


def _rowcount(status: str) -> int:
    """``UPDATE 12`` / ``DELETE 3`` / ``INSERT 0 7`` → the number of rows."""
    return int(status.rsplit(" ", 1)[-1])
