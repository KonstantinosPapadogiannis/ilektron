"""``reconcile_position_doubts`` against the real schema (``make up``, Postgres on :5442)."""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.position_doubts import PositionDoubt, reconcile_position_doubts

pytestmark = pytest.mark.integration

T0 = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(hours=1)
T2 = T0 + timedelta(hours=2)

KOKKONIS = PositionDoubt(
    location_id="GR-BLK-S1",
    kind="position",
    name_in_feed="Kokkonis Mercedes Benz",
    checked=date(2026, 12, 25),
    lat=35.3326,
    lon=25.336047,
    address="6ο χιλιόμετρο Σερρών-Θεσσαλονίκης, Σερρών",  # noqa: RUF001 (the feed's text)
    city="Λευκώνας",
    reason="The point is another station's, in Crete.",
    evidence="docs/evidence/f5-d3-position-doubts/review.md",
)
MELISSIA = PositionDoubt(
    location_id="GR-PPC-S2",
    kind="address",
    name_in_feed="G065 AB Melissia",
    checked=date(2026, 12, 25),
    lat=38.051594,
    lon=23.830796,
    address="AB  Melissia ",
    city="Chalkida",
    reason="The town is Chalkida; the point is in Melissia.",
    evidence="docs/evidence/f5-d3-position-doubts/review.md",
)


async def _seed(engine: AsyncEngine, doubt: PositionDoubt) -> None:
    async with driver_connection(engine) as conn:
        operator_id = await conn.fetchval(
            "INSERT INTO operators (country_code, party_id, name_raw)"
            " VALUES ('GR', 'TST', $1) RETURNING id",
            f"Operator of {doubt.location_id}",
        )
        await conn.execute(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city, postal_code,
                country, geom, publish, is_test, last_updated
            ) VALUES (
                $1, 'GR', 'TST', $2, $3, $4, $5, '00000', 'GRC',
                ST_SetSRID(ST_MakePoint($7, $6), 4326)::geography, true, false, $8
            )
            """,
            doubt.location_id,
            operator_id,
            doubt.name_in_feed,
            doubt.address,
            doubt.city,
            doubt.lat,
            doubt.lon,
            T0,
        )


async def _update(engine: AsyncEngine, sql: str, *args: Any) -> None:
    async with driver_connection(engine) as conn:
        await conn.execute(sql, *args)


async def _issues(engine: AsyncEngine) -> list[dict[str, Any]]:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT id, kind, severity, entity_type, entity_id, details::text AS details,"
            " first_seen_at,"
            " last_seen_at, resolved_at FROM data_quality_issues ORDER BY id"
        )
    return [{**dict(r), "details": json.loads(r["details"])} for r in rows]


async def test_each_held_doubt_opens_one_issue(engine: AsyncEngine) -> None:
    await _seed(engine, KOKKONIS)
    await _seed(engine, MELISSIA)
    counts = await reconcile_position_doubts(engine, (KOKKONIS, MELISSIA), now=T0)
    assert counts == {"held": 2, "opened": 2, "closed": 0, "not_held": 0}
    position, address = await _issues(engine)
    assert (position["kind"], position["severity"], position["entity_type"]) == (
        "position_doubt",
        "warning",
        "location",
    )
    assert (address["kind"], address["severity"]) == ("address_doubt", "info")
    assert position["entity_id"] == KOKKONIS.location_id
    assert position["first_seen_at"] == position["last_seen_at"] == T0
    assert position["resolved_at"] is None
    assert position["details"] == {
        "source": "config/position_doubts.yaml",
        "checked": "2026-12-25",
        "name_in_feed": "Kokkonis Mercedes Benz",
        "reason": "The point is another station's, in Crete.",
        "evidence": "docs/evidence/f5-d3-position-doubts/review.md",
        "checked_values": {
            "lat": 35.3326,
            "lon": 25.336047,
            "address": KOKKONIS.address,
            "city": "Λευκώνας",
        },
    }


async def test_a_second_run_keeps_the_same_issue(engine: AsyncEngine) -> None:
    await _seed(engine, KOKKONIS)
    await reconcile_position_doubts(engine, (KOKKONIS,), now=T0)
    counts = await reconcile_position_doubts(engine, (KOKKONIS,), now=T1)
    assert counts == {"held": 1, "opened": 0, "closed": 0, "not_held": 0}
    (issue,) = await _issues(engine)
    assert (issue["first_seen_at"], issue["last_seen_at"]) == (T0, T1)


async def test_a_moved_point_closes_it_and_says_why(
    engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    await _seed(engine, KOKKONIS)
    await reconcile_position_doubts(engine, (KOKKONIS,), now=T0)
    # The operator moves the pin to Serres.
    await _update(
        engine,
        "UPDATE locations SET geom = ST_SetSRID(ST_MakePoint(23.55, 41.05), 4326)::geography",
    )
    with caplog.at_level(logging.WARNING, logger="ilektron_worker.position_doubts"):
        counts = await reconcile_position_doubts(engine, (KOKKONIS,), now=T1)
    assert counts == {"held": 0, "opened": 0, "closed": 1, "not_held": 1}
    (issue,) = await _issues(engine)
    assert issue["resolved_at"] == T1
    assert issue["details"]["resolved_because"] == "point_changed"
    assert issue["details"]["reason"] == KOKKONIS.reason
    assert any(
        r.levelname == "WARNING" and getattr(r, "location_id", None) == KOKKONIS.location_id
        for r in caplog.records
    )


async def test_a_new_town_closes_an_address_doubt(engine: AsyncEngine) -> None:
    await _seed(engine, MELISSIA)
    await reconcile_position_doubts(engine, (MELISSIA,), now=T0)
    await _update(engine, "UPDATE locations SET city = 'Melissia'")
    await reconcile_position_doubts(engine, (MELISSIA,), now=T1)
    (issue,) = await _issues(engine)
    assert issue["resolved_at"] == T1
    assert issue["details"]["resolved_because"] == "address_changed"


async def test_an_entry_taken_off_the_list_is_closed(engine: AsyncEngine) -> None:
    await _seed(engine, KOKKONIS)
    await _seed(engine, MELISSIA)
    await reconcile_position_doubts(engine, (KOKKONIS, MELISSIA), now=T0)
    counts = await reconcile_position_doubts(engine, (MELISSIA,), now=T1)
    assert counts == {"held": 1, "opened": 0, "closed": 1, "not_held": 0}
    position, address = await _issues(engine)
    assert position["resolved_at"] == T1
    assert position["details"]["resolved_because"] == "removed_from_list"
    assert address["resolved_at"] is None


async def test_a_changed_kind_closes_the_old_issue_and_opens_the_new(
    engine: AsyncEngine,
) -> None:
    await _seed(engine, MELISSIA)
    await reconcile_position_doubts(engine, (MELISSIA,), now=T0)
    counts = await reconcile_position_doubts(engine, (replace(MELISSIA, kind="position"),), now=T1)
    assert counts == {"held": 1, "opened": 1, "closed": 1, "not_held": 0}
    old, new = await _issues(engine)
    assert (old["kind"], old["resolved_at"]) == ("address_doubt", T1)
    assert old["details"]["resolved_because"] == "removed_from_list"
    assert (new["kind"], new["severity"], new["resolved_at"]) == ("position_doubt", "warning", None)


async def test_a_station_back_to_the_checked_values_opens_a_new_issue(
    engine: AsyncEngine,
) -> None:
    await _seed(engine, MELISSIA)
    await reconcile_position_doubts(engine, (MELISSIA,), now=T0)
    await _update(engine, "UPDATE locations SET city = 'Melissia'")
    await reconcile_position_doubts(engine, (MELISSIA,), now=T1)
    await _update(engine, "UPDATE locations SET city = 'Chalkida'")
    counts = await reconcile_position_doubts(engine, (MELISSIA,), now=T2)
    assert counts == {"held": 1, "opened": 1, "closed": 0, "not_held": 0}
    closed, reopened = await _issues(engine)
    assert closed["resolved_at"] == T1
    assert (reopened["first_seen_at"], reopened["resolved_at"]) == (T2, None)


async def test_a_station_not_in_the_database_opens_nothing(engine: AsyncEngine) -> None:
    counts = await reconcile_position_doubts(engine, (KOKKONIS,), now=T0)
    assert counts == {"held": 0, "opened": 0, "closed": 0, "not_held": 1}
    assert await _issues(engine) == []


async def test_other_kinds_of_issue_are_left_alone(engine: AsyncEngine) -> None:
    await _seed(engine, MELISSIA)
    await _update(
        engine,
        "INSERT INTO data_quality_issues (kind, severity, entity_type, entity_id)"
        " VALUES ('vat_on_energy', 'info', 'location', $1)",
        MELISSIA.location_id,
    )
    await reconcile_position_doubts(engine, (), now=T0)
    (other,) = await _issues(engine)
    assert (other["kind"], other["resolved_at"]) == ("vat_on_energy", None)
