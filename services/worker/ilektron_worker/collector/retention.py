"""Partition maintenance for ``status_events`` (plan, decision 12): the migration seeds
the month it runs in and the next one; from there on this keeps the next month always
created ahead of need and drops whole months once they are older than the 13-month
retention. Raw rows beyond that keep no value for M6's same-month-last-year comparison,
so the partition is dropped outright rather than having its rows deleted one by one.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection

RETENTION_MONTHS = 13


def _month_start(day: date, add: int = 0) -> date:
    months = day.year * 12 + day.month - 1 + add
    return date(months // 12, months % 12 + 1, 1)


async def ensure_partitions(engine: AsyncEngine, *, now: datetime) -> dict[str, int]:
    """Create next month's ``status_events`` partition if it is missing, and drop any
    partition whose whole range is older than the retention window. Idempotent: running
    it again with the same ``now`` changes nothing.
    """
    due = _month_start(now.date(), 1)
    end = _month_start(due, 1)
    name = f"status_events_{due:%Y_%m}"
    cutoff = _month_start(now.date(), -RETENTION_MONTHS)

    async with driver_connection(engine) as conn, conn.transaction():
        created = await conn.fetchval(
            "SELECT NOT EXISTS (SELECT 1 FROM pg_inherits i JOIN pg_class c"
            " ON c.oid = i.inhrelid WHERE i.inhparent = 'status_events'::regclass"
            " AND c.relname = $1)",
            name,
        )
        if created:
            await conn.execute(
                f"CREATE TABLE {name} PARTITION OF status_events"
                f" FOR VALUES FROM ('{due.isoformat()} 00:00:00+00')"
                f" TO ('{end.isoformat()} 00:00:00+00')"
            )

        old_parts = await conn.fetch(
            "SELECT c.relname AS name FROM pg_inherits i JOIN pg_class c"
            " ON c.oid = i.inhrelid WHERE i.inhparent = 'status_events'::regclass"
            " AND c.relname < $1 ORDER BY 1",
            f"status_events_{cutoff:%Y_%m}",
        )
        for row in old_parts:
            await conn.execute(f"DROP TABLE {row['name']}")

    return {"created": 1 if created else 0, "dropped": len(old_parts)}
