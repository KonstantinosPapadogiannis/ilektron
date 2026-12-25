"""The staged swap against the real schema (``make up``, Postgres on :5442).

Each test starts from empty tables in ``ilektron_test`` and loads the cut MYFAH
fixtures, changed where the case needs it. The last test loads the full downloads in
``data/myfah/`` when they are there.
"""

from __future__ import annotations

import copy
import json
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.brands import BrandRule, load_brand_rules
from ilektron_worker.collector.swap import (
    SwapResult,
    record_failed_run,
    swap_dynamic,
    swap_static,
)
from ilektron_worker.ocpi.__main__ import summarize_dynamic, summarize_static
from ilektron_worker.ocpi.parse import FeedError, parse_dynamic, parse_static

pytestmark = pytest.mark.integration

FIXTURES = Path(__file__).parent / "fixtures" / "myfah"
FULL = Path(__file__).resolve().parents[3] / "data" / "myfah"
REPO_BRANDS = Path(__file__).resolve().parents[3] / "config" / "brands.yaml"
RAW_STATIC: dict[str, Any] = json.loads((FIXTURES / "static.json").read_text("utf-8-sig"))
RAW_DYNAMIC: dict[str, Any] = json.loads((FIXTURES / "dynamic.json").read_text("utf-8-sig"))

STATIC_ONLY = "GR-PPC-Scs43238-L"
DYNAMIC_ONLY = "GR-PPC-Scs43245-L"
PLAIN = "GR-PPC-Scs32622-L"  # four EVSEs, one tariff per connector
TEST_LOCATION = "GR-JLT-S485"

# Columns that move on every run by design; everything else must stay put.
VOLATILE = "ARRAY['last_seen_at', 'status_seen_at']"
SNAPSHOT_TABLES = (
    "operators", "locations", "evses", "connectors", "tariffs", "tariff_price_components",
    "connector_tariffs",
)  # fmt: skip


def _doc(raw: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(raw)


def _bytes(doc: dict[str, Any]) -> bytes:
    return json.dumps(doc, ensure_ascii=False).encode()


def _location(doc: dict[str, Any], location_id: str) -> dict[str, Any]:
    loc: dict[str, Any] = next(x for x in doc["Locations"] if x["id"] == location_id)
    return loc


def _without(doc: dict[str, Any], *ids: str) -> dict[str, Any]:
    doc["Locations"] = [x for x in doc["Locations"] if x["id"] not in ids]
    return doc


def _frozen_dynamic() -> dict[str, Any]:
    """A dynamic doc with every known EVSE's status forced back to the static seed's,
    so a swap against it is a genuine no-op transition-wise -- the real fixture has 26
    EVSEs whose status already differs from the static one (used elsewhere to test
    ordinary status updates), which would read as spurious transitions here."""
    doc = _doc(RAW_DYNAMIC)
    static_status = {
        (loc["id"], e["uid"]): e["status"] for loc in RAW_STATIC["Locations"] for e in loc["evses"]
    }
    for loc in doc["Locations"]:
        for e in loc["evses"]:
            status = static_status.get((loc["id"], e["uid"]))
            if status is not None:
                e["status"] = status
    return doc


async def _static(engine: AsyncEngine, doc: dict[str, Any], **kw: Any) -> SwapResult:
    return await swap_static(engine, parse_static(_bytes(doc)), **kw)


async def _dynamic(engine: AsyncEngine, doc: dict[str, Any]) -> SwapResult:
    return await swap_dynamic(engine, parse_dynamic(_bytes(doc)))


async def _fetch(engine: AsyncEngine, sql: str, *args: Any) -> list[dict[str, Any]]:
    async with driver_connection(engine) as conn:
        return [dict(r) for r in await conn.fetch(sql, *args)]


async def _val(engine: AsyncEngine, sql: str, *args: Any) -> Any:
    async with driver_connection(engine) as conn:
        return await conn.fetchval(sql, *args)


async def _snapshot(engine: AsyncEngine) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    async with driver_connection(engine) as conn:
        for table in SNAPSHOT_TABLES:
            # Fixed table names from SNAPSHOT_TABLES, no input.
            sql = f"SELECT (to_jsonb(t) - {VOLATILE})::text AS j FROM {table} t ORDER BY 1"  # noqa: S608
            rows = await conn.fetch(sql)
            out[table] = [r["j"] for r in rows]
    return out


def _assert_ok(result: SwapResult) -> dict[str, int]:
    assert result.outcome == "ok", result.error
    return result.counts


def _distinct_tariffs(connector: Any) -> int:
    return len({t.content_hash for t in connector.tariffs})


def _repeated_tariffs(feed: Any) -> int:
    """Links the feed gives a tariff a connector already lists (ZAP Taxi Club's hubs)."""
    return sum(
        len(c.tariffs) - _distinct_tariffs(c)
        for loc in feed.locations
        for e in loc.evses
        for c in e.connectors
    )


# --- static -----------------------------------------------------------------------------


async def test_static_counts_match_the_parser_summary(engine: AsyncEngine) -> None:
    feed = parse_static(_bytes(_doc(RAW_STATIC)))
    summary = summarize_static(feed)
    counts = _assert_ok(await swap_static(engine, feed))

    assert counts["locations_new"] == summary["locations"] == 17
    assert counts["evses_new"] == summary["evses"]
    assert counts["connectors_new"] == summary["connectors"]
    rows = await _fetch(
        engine,
        """
        SELECT (SELECT count(*) FROM locations) AS locations,
               (SELECT count(*) FROM locations WHERE publish) AS published,
               (SELECT count(*) FROM evses) AS evses,
               (SELECT count(*) FROM connectors) AS connectors,
               (SELECT count(DISTINCT party_id) FROM locations) AS party_ids
        """,
    )
    assert rows[0] == {k: summary[k] for k in rows[0]}
    statuses = await _fetch(engine, "SELECT status, count(*) AS n FROM evses GROUP BY 1")
    assert {r["status"]: r["n"] for r in statuses} == summary["statuses"]

    run = await _fetch(engine, "SELECT feed, outcome, counts, error FROM sync_runs")
    assert len(run) == 1
    assert run[0].pop("counts") == counts
    assert run == [{"feed": "static", "outcome": "ok", "error": None}]


async def test_static_keeps_the_source_values(engine: AsyncEngine) -> None:
    feed = parse_static(_bytes(_doc(RAW_STATIC)))
    _assert_ok(await swap_static(engine, feed))

    # The owner is stored (never exposed: that is the API's job, Φ1-T5).
    owners = {loc.id: loc.owner.name for loc in feed.locations if loc.owner}
    stored = await _fetch(
        engine, "SELECT id, owner_name FROM locations WHERE owner_name IS NOT NULL"
    )
    assert {r["id"]: r["owner_name"] for r in stored} == owners

    loc = next(x for x in feed.locations if x.id == PLAIN)
    geo = await _fetch(
        engine,
        "SELECT ST_Y(geom::geometry) AS lat, ST_X(geom::geometry) AS lon, ST_SRID(geom) AS srid"
        " FROM locations WHERE id = $1",
        PLAIN,
    )
    assert geo == [
        {
            "lat": float(loc.coordinates.latitude),
            "lon": float(loc.coordinates.longitude),
            "srid": 4326,
        }
    ]

    # No operator in the source: one operator row with a NULL name, not a crash.
    no_op = await _fetch(
        engine,
        "SELECT o.name_raw FROM locations l JOIN operators o ON o.id = l.operator_id"
        " WHERE l.id = 'GR-FRZ-S157889'",
    )
    assert no_op == [{"name_raw": None}]

    # kW from max_electric_power in W, NULL when the source leaves it out.
    kw = await _fetch(
        engine,
        "SELECT c.max_electric_power AS w, c.kw FROM connectors c JOIN evses e ON e.id = c.evse_id"
        " WHERE e.location_id IN ($1, 'GR-EVZ-Sveefil-62200316')",
        PLAIN,
    )
    assert {(r["w"], r["kw"]) for r in kw} >= {(22000, Decimal("22.0")), (None, None)}

    # The same EVSE uid at two locations is two EVSEs.
    shared = await _val(
        engine,
        "SELECT count(DISTINCT location_id) FROM evses WHERE ocpi_uid IN"
        " (SELECT ocpi_uid FROM evses WHERE location_id = 'GR-PPC-Scs32624-L')"
        " AND location_id IN ('GR-PPC-Scs32624-L', 'GR-PPC-Scs42741-L')",
    )
    assert shared == 2


async def test_test_locations_are_flagged_and_follow_the_list(engine: AsyncEngine) -> None:
    doc = _doc(RAW_STATIC)
    fake = copy.deepcopy(_location(doc, PLAIN))
    fake.update(id=TEST_LOCATION, party_id="JLT", name="TEST locc")
    doc["Locations"].append(fake)

    _assert_ok(await _static(engine, doc, test_location_ids={TEST_LOCATION}))
    flagged = await _fetch(engine, "SELECT id FROM locations WHERE is_test")
    assert flagged == [{"id": TEST_LOCATION}]

    # Taken off the list: the flag follows on the next run.
    _assert_ok(await _static(engine, doc, test_location_ids=()))
    assert await _val(engine, "SELECT count(*) FROM locations WHERE is_test") == 0


# --- brand resolution (Φ1-T6, ADR 0012, decision N6) ---------------------------------


async def test_brand_resolution_is_a_noop_without_rules(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    assert await _val(engine, "SELECT count(*) FROM brands") == 0
    assert await _val(engine, "SELECT count(*) FROM locations WHERE brand_id IS NOT NULL") == 0


async def test_brand_resolution_against_the_repo_rules(engine: AsyncEngine) -> None:
    rules = load_brand_rules(REPO_BRANDS)
    counts = _assert_ok(await _static(engine, _doc(RAW_STATIC), brand_rules=rules))
    assert counts["brands_new"] > 0

    brands = await _fetch(
        engine,
        "SELECT l.id, b.slug, b.display_name FROM locations l"
        " LEFT JOIN brands b ON b.id = l.brand_id ORDER BY l.id",
    )
    by_id = {r["id"]: (r["slug"], r["display_name"]) for r in brands}

    # DEI Blue (party_id PPC): every PPC location resolves to the same brand.
    assert by_id["GR-PPC-Scs32622-L"] == ("dei-blue", "DEI Blue")
    assert by_id["GR-PPC-Scs43238-L"] == ("dei-blue", "DEI Blue")

    # ERMIS A.E.M.E.E. with suboperator "nrg" resolves to the nrg brand, not "ermis".
    assert by_id["GR-NRG-S5"] == ("nrg", "nrg")
    assert by_id["GR-NRG-S27"] == ("nrg", "nrg")

    # Other single-operator brands from the fixture.
    assert by_id["GR-HEC-SR140"] == ("eko-charge-and-go", "EKO Charge&Go")
    assert by_id["GR-EVZ-Sveefil-62200316"] == ("evziiin", "EVZIIIN")
    assert by_id["GR-EVR-S6"] == ("plugq-roaming", "PlugQ Roaming")
    assert by_id["GR-EMU-S3267215084545057262019699-L"] == ("ev-loader", "EV Loader")
    assert by_id["GR-ZAP-S1"] == ("zap-taxi-club", "ZAP Taxi Club")

    # FRZ has no operator name in the feed (unnamed rule): documented, never a real
    # brands row, so brand_id stays NULL rather than inventing a name (ADR 0012).
    assert by_id["GR-FRZ-S157889"] == (None, None)
    assert await _val(engine, "SELECT slug FROM brands WHERE slug LIKE 'unnamed%'") is None


async def test_brand_resolution_follows_up_when_the_file_changes(engine: AsyncEngine) -> None:
    empty_rules: tuple[BrandRule, ...] = ()
    _assert_ok(await _static(engine, _doc(RAW_STATIC), brand_rules=empty_rules))
    assert (
        await _val(engine, "SELECT brand_id FROM locations WHERE id = 'GR-PPC-Scs32622-L'") is None
    )

    rules = load_brand_rules(REPO_BRANDS)
    _assert_ok(await _static(engine, _doc(RAW_STATIC), brand_rules=rules))
    slug = await _val(
        engine,
        "SELECT b.slug FROM locations l JOIN brands b ON b.id = l.brand_id"
        " WHERE l.id = 'GR-PPC-Scs32622-L'",
    )
    assert slug == "dei-blue"


async def test_an_individual_operator_name_is_still_a_real_brand_row(
    engine: AsyncEngine,
) -> None:
    """Decision N6 hides the person's name behind a fixed display string, but that is
    still a genuine brands row (unlike the "unnamed" rules) -- the API shows the
    display_name it finds via brand_id, same as any other brand."""
    doc = _doc(RAW_STATIC)
    fake = copy.deepcopy(_location(doc, PLAIN))
    fake.update(id="GR-WOR-Sindividual", party_id="WOR")
    fake["operator"] = {"name": "Νίκος Καλλίγερος"}
    doc["Locations"].append(fake)

    rules = load_brand_rules(REPO_BRANDS)
    _assert_ok(await _static(engine, doc, brand_rules=rules))
    row = await _fetch(
        engine,
        "SELECT b.slug, b.display_name FROM locations l JOIN brands b ON b.id = l.brand_id"
        " WHERE l.id = 'GR-WOR-Sindividual'",
    )
    assert row == [
        {"slug": "individual-kalligeros", "display_name": "Ανεξάρτητος φορέας λειτουργίας"}
    ]


async def test_swap_is_idempotent(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    before = await _snapshot(engine)

    again_static = _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    again_dynamic = _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))

    assert await _snapshot(engine) == before
    for key in (
        "operators_new", "locations_new", "locations_restored", "locations_removed",
        "evses_new", "evses_restored", "evses_removed", "connectors_new",
        "connectors_restored", "connectors_removed",
    ):  # fmt: skip
        assert again_static[key] == 0, key
    for key in ("status_changes", "tariffs_new", "tariff_links_added", "tariff_links_removed"):
        assert again_dynamic[key] == 0, key
    assert await _val(engine, "SELECT count(*) FROM sync_runs WHERE outcome = 'ok'") == 4


async def test_removed_at_is_set_and_cleared(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))

    # A whole location and one EVSE of another location leave the file.
    doc = _without(_doc(RAW_STATIC), STATIC_ONLY)
    plain = _location(doc, PLAIN)
    gone_uid = plain["evses"].pop()["uid"]
    counts = _assert_ok(await _static(engine, doc))
    assert counts["locations_removed"] == 1
    assert counts["evses_removed"] == 1 + await _val(
        engine, "SELECT count(*) FROM evses WHERE location_id = $1", STATIC_ONLY
    )
    removed = await _fetch(
        engine,
        "SELECT id FROM locations WHERE removed_at IS NOT NULL"
        " UNION ALL SELECT ocpi_uid FROM evses WHERE removed_at IS NOT NULL"
        " AND location_id = $1",
        PLAIN,
    )
    assert {r["id"] for r in removed} == {STATIC_ONLY, gone_uid}
    # Rows are kept, never deleted.
    assert await _val(engine, "SELECT count(*) FROM locations") == 17
    ids_before = await _fetch(engine, "SELECT id, ocpi_uid FROM evses ORDER BY id")

    # Both come back: removed_at returns to NULL on the same rows.
    counts = _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    assert counts["locations_restored"] == 1
    assert counts["locations_new"] == 0
    assert counts["evses_new"] == 0
    assert await _val(engine, "SELECT count(*) FROM locations WHERE removed_at IS NOT NULL") == 0
    assert await _val(engine, "SELECT count(*) FROM evses WHERE removed_at IS NOT NULL") == 0
    assert await _val(engine, "SELECT count(*) FROM connectors WHERE removed_at IS NOT NULL") == 0
    assert await _fetch(engine, "SELECT id, ocpi_uid FROM evses ORDER BY id") == ids_before


async def test_an_invalid_location_is_held_not_removed(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    before = await _snapshot(engine)

    doc = _doc(RAW_STATIC)
    del _location(doc, PLAIN)["address"]
    counts = _assert_ok(await _static(engine, doc))

    assert counts["record_errors"] == 1
    assert counts["locations_held"] == 1
    assert counts["locations_removed"] == counts["evses_removed"] == 0
    assert await _snapshot(engine) == before


async def test_a_failed_swap_rolls_back(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    before = await _snapshot(engine)

    # Valid OCPI, but the voltage overflows the integer column at the connectors step,
    # after locations and EVSEs have already been written inside the transaction.
    doc = _without(_doc(RAW_STATIC), STATIC_ONLY)
    _location(doc, PLAIN)["evses"][0]["connectors"][0]["max_voltage"] = 2**40
    _location(doc, PLAIN)["name"] = "renamed in a file that fails"
    result = await _static(engine, doc)

    assert result.outcome == "failed"
    assert result.error is not None and "out of range" in result.error
    assert await _snapshot(engine) == before
    runs = await _fetch(engine, "SELECT feed, outcome, error FROM sync_runs ORDER BY id")
    assert [r["outcome"] for r in runs] == ["ok", "ok", "failed"]
    assert runs[-1]["error"] == result.error

    # The next good file goes in as usual.
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))


async def test_a_broken_file_is_recorded_and_writes_nothing(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    before = await _snapshot(engine)

    with pytest.raises(FeedError) as caught:
        parse_static(b'{"Locations": [')
    run_id = await record_failed_run(engine, "static", caught.value, started_at=datetime.now(UTC))
    run = await _fetch(engine, "SELECT outcome, error FROM sync_runs WHERE id = $1", run_id)
    assert run == [{"outcome": "failed", "error": f"FeedError: {caught.value}"}]
    assert await _snapshot(engine) == before


async def test_a_large_drop_is_rejected(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    before = await _snapshot(engine)

    ids = [x["id"] for x in RAW_STATIC["Locations"]][:5]
    result = await _static(engine, _without(_doc(RAW_STATIC), *ids))

    assert result.outcome == "rejected"
    assert result.counts["valid"] == 12
    assert result.counts["active_locations_before"] == 17
    assert await _snapshot(engine) == before
    assert (
        await _val(engine, "SELECT outcome FROM sync_runs ORDER BY id DESC LIMIT 1") == "rejected"
    )


# --- dynamic ----------------------------------------------------------------------------


async def test_dynamic_updates_known_pairs_only(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    feed = parse_dynamic(_bytes(_doc(RAW_DYNAMIC)))
    summary = summarize_dynamic(feed)
    counts = _assert_ok(await swap_dynamic(engine, feed))

    unknown = next(x for x in feed.locations if x.id == DYNAMIC_ONLY)
    assert counts["locations_unknown"] == 1
    assert counts["evses_unknown"] == len(unknown.evses)
    assert counts["evses"] == summary["evses"]
    assert await _val(engine, "SELECT count(*) FROM locations WHERE id = $1", DYNAMIC_ONLY) == 0
    assert await _val(engine, "SELECT count(*) FROM locations") == 17

    # Every EVSE of the file that the static data has now carries the dynamic status.
    expected = {
        (loc.id, e.uid): e.status.value
        for loc in feed.locations
        if loc.id != DYNAMIC_ONLY
        for e in loc.evses
    }
    rows = await _fetch(engine, "SELECT location_id, ocpi_uid, status FROM evses")
    stored = {(r["location_id"], r["ocpi_uid"]): r["status"] for r in rows}
    assert {k: stored[k] for k in expected} == expected

    # One link per (known connector, distinct tariff); NUMERIC prices. The cut file has
    # ZAP Taxi Club connectors that list one tariff twice: linked once, and counted.
    links = sum(
        _distinct_tariffs(c)
        for loc in feed.locations
        if loc.id != DYNAMIC_ONLY
        for e in loc.evses
        for c in e.connectors
    )
    assert _repeated_tariffs(feed) > 0
    assert counts["tariff_links_duplicates"] == _repeated_tariffs(feed)
    assert counts["tariff_links"] == links
    assert await _val(engine, "SELECT count(*) FROM connector_tariffs") == links
    assert await _val(engine, "SELECT count(*) FROM tariffs") == summary["distinct_tariffs"]
    dei = await _val(
        engine,
        "SELECT max(n) FROM (SELECT count(*) AS n FROM connector_tariffs GROUP BY connector_id) x",
    )
    assert dei >= 2
    price_type = await _val(
        engine,
        "SELECT data_type FROM information_schema.columns"
        " WHERE table_name = 'tariff_price_components' AND column_name = 'price'",
    )
    assert price_type == "numeric"


async def test_a_status_transition_moves_status_since(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    evse = _location(_doc(RAW_DYNAMIC), PLAIN)["evses"][1]
    assert evse["status"] == "AVAILABLE"
    sql = (
        "SELECT status, status_since, last_updated FROM evses"
        " WHERE location_id = $1 AND ocpi_uid = $2"
    )
    first = (await _fetch(engine, sql, PLAIN, evse["uid"]))[0]

    # Same status, newer timestamp: status_since stays.
    doc = _doc(RAW_DYNAMIC)
    _location(doc, PLAIN)["evses"][1]["last_updated"] = "2026-12-17T12:00:00"
    counts = _assert_ok(await _dynamic(engine, doc))
    assert counts["status_changes"] == 0
    row = (await _fetch(engine, sql, PLAIN, evse["uid"]))[0]
    assert row["status_since"] == first["status_since"]
    assert row["last_updated"] > first["last_updated"]

    # A transition: status_since becomes the source's time of the change.
    _location(doc, PLAIN)["evses"][1].update(status="CHARGING", last_updated="2026-12-17T12:05:00")
    counts = _assert_ok(await _dynamic(engine, doc))
    assert counts["status_changes"] == 1
    row = (await _fetch(engine, sql, PLAIN, evse["uid"]))[0]
    assert row["status"] == "CHARGING"
    assert row["status_since"] == row["last_updated"]
    assert row["status_since"].isoformat() == "2026-12-17T12:05:00+00:00"


async def test_a_status_transition_writes_a_status_event(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    _assert_ok(await _dynamic(engine, _frozen_dynamic()))
    assert await _val(engine, "SELECT count(*) FROM status_events") == 0

    doc = _frozen_dynamic()
    evse = _location(doc, PLAIN)["evses"][1]
    assert evse["status"] == "AVAILABLE"
    evse.update(status="CHARGING", last_updated="2026-12-17T12:05:00")
    counts = _assert_ok(await _dynamic(engine, doc))
    assert counts["status_changes"] == 1

    run_id = await _val(engine, "SELECT id FROM sync_runs WHERE outcome = 'ok' ORDER BY id DESC")
    rows = await _fetch(
        engine,
        """
        SELECT se.status, se.previous_status, se.source_last_updated, se.sync_run_id
        FROM status_events se JOIN evses e ON e.id = se.evse_id
        WHERE e.location_id = $1 AND e.ocpi_uid = $2
        """,
        PLAIN,
        evse["uid"],
    )
    assert rows == [
        {
            "status": "CHARGING",
            "previous_status": "AVAILABLE",
            "source_last_updated": datetime(2026, 12, 17, 12, 5, tzinfo=UTC),
            "sync_run_id": run_id,
        }
    ]

    # A same-status run (the idempotent case) writes no new event.
    again = _assert_ok(await _dynamic(engine, doc))
    assert again["status_changes"] == 0
    assert await _val(engine, "SELECT count(*) FROM status_events") == 1

    # A second real transition adds a second row; the first is never overwritten.
    evse.update(status="OUTOFORDER", last_updated="2026-12-17T12:10:00")
    _assert_ok(await _dynamic(engine, doc))
    rows = await _fetch(
        engine,
        """
        SELECT se.status, se.previous_status FROM status_events se JOIN evses e ON e.id = se.evse_id
        WHERE e.location_id = $1 AND e.ocpi_uid = $2 ORDER BY se.observed_at
        """,
        PLAIN,
        evse["uid"],
    )
    assert rows == [
        {"status": "CHARGING", "previous_status": "AVAILABLE"},
        {"status": "OUTOFORDER", "previous_status": "CHARGING"},
    ]


async def test_an_evses_first_appearance_writes_no_status_event(engine: AsyncEngine) -> None:
    # The static seed sets the initial status (Φ1-T2); it is not a transition the
    # dynamic swap has seen, so it must not get an event of its own.
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    assert await _val(engine, "SELECT count(*) FROM status_events") == 0
    _assert_ok(await _dynamic(engine, _frozen_dynamic()))
    assert await _val(engine, "SELECT count(*) FROM status_events") == 0


async def test_operator_heartbeat_moves_only_on_a_real_change(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    operator_id = await _val(engine, "SELECT operator_id FROM locations WHERE id = $1", PLAIN)

    # First dynamic pass: every EVSE gets status_seen_at but nothing has transitioned
    # yet (the static seed already matches), so the heartbeat has no last_change_at.
    _assert_ok(await _dynamic(engine, _frozen_dynamic()))
    hb = (
        await _fetch(
            engine,
            "SELECT last_change_at, checked_at FROM operator_heartbeats WHERE operator_id = $1",
            operator_id,
        )
    )[0]
    assert hb["last_change_at"] is None
    first_checked_at = hb["checked_at"]

    # A no-op pass: checked_at moves (we ran), last_change_at does not (nothing changed).
    doc = _frozen_dynamic()
    _assert_ok(await _dynamic(engine, doc))
    hb = (
        await _fetch(
            engine,
            "SELECT last_change_at, checked_at FROM operator_heartbeats WHERE operator_id = $1",
            operator_id,
        )
    )[0]
    assert hb["last_change_at"] is None
    assert hb["checked_at"] > first_checked_at

    # A real transition on this operator's EVSE: last_change_at becomes the source's
    # last_updated of that transition.
    evse = _location(doc, PLAIN)["evses"][1]
    evse.update(status="CHARGING", last_updated="2026-12-17T12:05:00")
    _assert_ok(await _dynamic(engine, doc))
    hb = (
        await _fetch(
            engine,
            "SELECT last_change_at FROM operator_heartbeats WHERE operator_id = $1",
            operator_id,
        )
    )[0]
    assert hb["last_change_at"] == datetime(2026, 12, 17, 12, 5, tzinfo=UTC)


async def test_every_known_operator_gets_a_heartbeat_row(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    operators = await _val(engine, "SELECT count(*) FROM operators")
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    assert await _val(engine, "SELECT count(*) FROM operator_heartbeats") == operators

    # Idempotent: a second pass does not duplicate rows.
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    assert await _val(engine, "SELECT count(*) FROM operator_heartbeats") == operators


async def test_a_price_change_adds_a_tariff_and_moves_the_link(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    _assert_ok(await _dynamic(engine, _doc(RAW_DYNAMIC)))
    tariffs_before = await _val(engine, "SELECT count(*) FROM tariffs")

    doc = _doc(RAW_DYNAMIC)
    connector = _location(doc, PLAIN)["evses"][0]["connectors"][0]
    component = connector["_openapiTariffs"][0]["elements"][0]["price_components"][0]
    component["price"] = "0.987"
    counts = _assert_ok(await _dynamic(engine, doc))

    assert counts["tariffs_new"] == 1
    assert counts["tariff_links_removed"] == counts["tariff_links_added"] == 1
    assert await _val(engine, "SELECT count(*) FROM tariffs") == tariffs_before + 1
    price = await _val(
        engine,
        """
        SELECT p.price FROM connector_tariffs ct
        JOIN connectors c ON c.id = ct.connector_id JOIN evses e ON e.id = c.evse_id
        JOIN tariff_price_components p ON p.tariff_id = ct.tariff_id
        WHERE e.location_id = $1 AND c.ocpi_id = $2
          AND p.element_index = 0 AND p.component_index = 0
        """,
        PLAIN,
        connector["id"],
    )
    assert price == Decimal("0.987")

    # A connector listed without tariffs loses its links.
    connector["_openapiTariffs"] = []
    counts = _assert_ok(await _dynamic(engine, doc))
    assert counts["tariff_links_removed"] == 1
    assert counts["tariffs_new"] == 0


async def _links(engine: AsyncEngine, location_id: str, evse_uid: str, ocpi_id: str) -> list:
    """(position, first price) of one connector's links, in position order."""
    rows = await _fetch(
        engine,
        """
        SELECT ct.position, p.price FROM connector_tariffs ct
        JOIN connectors c ON c.id = ct.connector_id JOIN evses e ON e.id = c.evse_id
        JOIN tariff_price_components p ON p.tariff_id = ct.tariff_id
        WHERE e.location_id = $1 AND e.ocpi_uid = $2 AND c.ocpi_id = $3
          AND p.element_index = 0 AND p.component_index = 0
        ORDER BY ct.position
        """,
        location_id,
        evse_uid,
        ocpi_id,
    )
    return [(r["position"], r["price"]) for r in rows]


def _listed_twice(doc: dict[str, Any]) -> tuple[str, str, Decimal]:
    """Gives PLAIN's first connector ZAP Taxi Club's shape, one tariff twice and another
    after them, {90, 90, 89}; returns the EVSE, the connector and the first tariff's price."""
    evse = _location(doc, PLAIN)["evses"][0]
    connector = evse["connectors"][0]
    first = connector["_openapiTariffs"][0]
    other = copy.deepcopy(first)
    other["elements"][0]["price_components"][0]["price"] = "0.987"
    connector["_openapiTariffs"] = [first, copy.deepcopy(first), other]
    price = Decimal(str(first["elements"][0]["price_components"][0]["price"]))
    return evse["uid"], connector["id"], price


async def test_a_tariff_listed_twice_on_a_connector_is_linked_once(engine: AsyncEngine) -> None:
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    doc = _doc(RAW_DYNAMIC)
    evse_uid, ocpi_id, price = _listed_twice(doc)
    counts = _assert_ok(await _dynamic(engine, doc))

    # Each tariff once, at positions 0, 1, ... in the order the feed first lists them.
    assert await _links(engine, PLAIN, evse_uid, ocpi_id) == [(0, price), (1, Decimal("0.987"))]
    assert counts["tariff_links_duplicates"] == _repeated_tariffs(parse_dynamic(_bytes(doc)))


async def test_a_link_repeated_by_an_earlier_sync_goes_at_the_next(engine: AsyncEngine) -> None:
    """The collector linked a repeated tariff at every position it was listed at until
    25/12/2026; the first sync after the change takes the repeat away."""
    _assert_ok(await _static(engine, _doc(RAW_STATIC)))
    doc = _doc(RAW_DYNAMIC)
    evse_uid, ocpi_id, price = _listed_twice(doc)
    _assert_ok(await _dynamic(engine, doc))
    # What the collector wrote before: {90, 90, 89} at positions 0, 1, 2.
    async with driver_connection(engine) as conn:
        connector_id = await conn.fetchval(
            "SELECT c.id FROM connectors c JOIN evses e ON e.id = c.evse_id"
            " WHERE e.location_id = $1 AND e.ocpi_uid = $2 AND c.ocpi_id = $3",
            PLAIN,
            evse_uid,
            ocpi_id,
        )
        first, other = [
            r["tariff_id"]
            for r in await conn.fetch(
                "SELECT tariff_id FROM connector_tariffs WHERE connector_id = $1"
                " GROUP BY tariff_id ORDER BY min(position)",
                connector_id,
            )
        ]
        await conn.execute("DELETE FROM connector_tariffs WHERE connector_id = $1", connector_id)
        await conn.executemany(
            "INSERT INTO connector_tariffs (connector_id, position, tariff_id) VALUES ($1, $2, $3)",
            [(connector_id, 0, first), (connector_id, 1, first), (connector_id, 2, other)],
        )
    assert await _links(engine, PLAIN, evse_uid, ocpi_id) == [
        (0, price),
        (1, price),
        (2, Decimal("0.987")),
    ]

    counts = _assert_ok(await _dynamic(engine, doc))

    assert await _links(engine, PLAIN, evse_uid, ocpi_id) == [(0, price), (1, Decimal("0.987"))]
    assert counts["tariff_links_removed"] == 2
    assert counts["tariff_links_added"] == 1


# --- the full downloads ---------------------------------------------------------------------


@pytest.mark.skipif(not (FULL / "static.zip").exists(), reason="no data/myfah/*.zip downloads")
async def test_full_files_match_the_parser_summary(engine: AsyncEngine) -> None:
    static = parse_static((FULL / "static.zip").read_bytes())
    dynamic = parse_dynamic((FULL / "dynamic.zip").read_bytes())
    s_sum, d_sum = summarize_static(static), summarize_dynamic(dynamic)
    s_counts = _assert_ok(await swap_static(engine, static))
    d_counts = _assert_ok(await swap_dynamic(engine, dynamic))

    db = (
        await _fetch(
            engine,
            """
            SELECT (SELECT count(*) FROM locations) AS locations,
                   (SELECT count(*) FROM locations WHERE publish) AS published,
                   (SELECT count(*) FROM evses) AS evses,
                   (SELECT count(*) FROM connectors) AS connectors,
                   (SELECT count(DISTINCT party_id) FROM locations) AS party_ids,
                   (SELECT count(*) FROM tariffs) AS distinct_tariffs
            """,
        )
    )[0]
    expected = {k: s_sum[k] for k in ("locations", "published", "evses", "connectors", "party_ids")}
    assert db == expected | {"distinct_tariffs": d_sum["distinct_tariffs"]}
    assert s_counts["record_errors"] == s_sum["record_errors"]

    # Unknown pairs, worked out here from the parsed files alone.
    s_locs = {x.id for x in static.locations}
    s_evses = {(x.id, e.uid) for x in static.locations for e in x.evses}
    s_conns = {(x.id, e.uid, c.id) for x in static.locations for e in x.evses for c in e.connectors}
    d_evses = Counter((x.id, e.uid) in s_evses for x in dynamic.locations for e in x.evses)
    d_links = sum(
        _distinct_tariffs(c)
        for x in dynamic.locations
        for e in x.evses
        for c in e.connectors
        if (x.id, e.uid, c.id) in s_conns
    )
    assert d_counts["tariff_links_duplicates"] == _repeated_tariffs(dynamic)
    assert d_counts["locations_unknown"] == len({x.id for x in dynamic.locations} - s_locs)
    assert d_counts["evses_known"] == d_evses[True]
    assert d_counts["evses_unknown"] == d_evses[False]
    assert d_counts["tariff_links"] == d_links
    assert await _val(engine, "SELECT count(*) FROM connector_tariffs") == d_links
    assert await _val(engine, "SELECT count(*) FROM sync_runs WHERE outcome = 'ok'") == 2
