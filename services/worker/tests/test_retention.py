"""Partition maintenance for ``status_events`` against the real schema (``make up``,
Postgres on :5442): creating the next month ahead of need and dropping months past the
13-month retention (plan, decision 12).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.collector.retention import ensure_partitions

pytestmark = pytest.mark.integration


def _month_start(day: date, add: int = 0) -> date:
    months = day.year * 12 + day.month - 1 + add
    return date(months // 12, months % 12 + 1, 1)


async def _partitions(engine: AsyncEngine) -> dict[str, str]:
    async with driver_connection(engine) as conn:
        await conn.execute("SET TIME ZONE 'UTC'")
        rows = await conn.fetch(
            "SELECT c.relname, pg_get_expr(c.relpartbound, c.oid) AS bound"
            " FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid"
            " WHERE i.inhparent = 'status_events'::regclass ORDER BY 1"
        )
        return {r["relname"]: r["bound"] for r in rows}


def _bound(start: date, end: date) -> str:
    return (
        f"FOR VALUES FROM ('{start.isoformat()} 00:00:00+00') TO ('{end.isoformat()} 00:00:00+00')"
    )


async def test_running_it_again_right_away_adds_nothing(engine: AsyncEngine) -> None:
    # The migration already seeded this month and next; a maintenance pass the same
    # month must not create or drop anything.
    before = await _partitions(engine)
    counts = await ensure_partitions(engine, now=datetime.now(UTC))
    assert counts == {"created": 0, "dropped": 0}
    assert await _partitions(engine) == before


async def test_it_creates_the_month_after_next_when_run_near_the_end_of_this_one(
    engine: AsyncEngine,
) -> None:
    today = datetime.now(UTC)
    # One day before next month's own partition would otherwise be the last one covered:
    # simulate running "as of" the start of next month, so the month after it is due.
    next_month = _month_start(today.date(), 1)
    as_of = datetime(next_month.year, next_month.month, 1, tzinfo=UTC)

    counts = await ensure_partitions(engine, now=as_of)
    assert counts["created"] == 1

    due = _month_start(next_month, 1)
    name = f"status_events_{due:%Y_%m}"
    parts = await _partitions(engine)
    assert name in parts
    assert parts[name] == _bound(due, _month_start(due, 1))

    # Running it again for the same "now" is a no-op: the partition already exists.
    again = await ensure_partitions(engine, now=as_of)
    assert again["created"] == 0


async def test_it_drops_a_partition_past_the_retention_window(engine: AsyncEngine) -> None:
    old_month = _month_start(datetime.now(UTC).date(), -14)
    name = f"status_events_{old_month:%Y_%m}"
    end = _month_start(old_month, 1)
    async with driver_connection(engine) as conn:
        await conn.execute(
            f"CREATE TABLE {name} PARTITION OF status_events"
            f" FOR VALUES FROM ('{old_month.isoformat()} 00:00:00+00')"
            f" TO ('{end.isoformat()} 00:00:00+00')"
        )

    counts = await ensure_partitions(engine, now=datetime.now(UTC))
    assert counts["dropped"] == 1
    assert name not in await _partitions(engine)


async def test_it_keeps_a_partition_inside_the_retention_window(engine: AsyncEngine) -> None:
    kept_month = _month_start(datetime.now(UTC).date(), -12)
    name = f"status_events_{kept_month:%Y_%m}"
    end = _month_start(kept_month, 1)
    async with driver_connection(engine) as conn:
        await conn.execute(
            f"CREATE TABLE {name} PARTITION OF status_events"
            f" FOR VALUES FROM ('{kept_month.isoformat()} 00:00:00+00')"
            f" TO ('{end.isoformat()} 00:00:00+00')"
        )

    counts = await ensure_partitions(engine, now=datetime.now(UTC))
    assert counts["dropped"] == 0
    assert name in await _partitions(engine)
