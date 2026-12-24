"""Alembic upgrade, check and downgrade on a scratch database (``make up``, :5442)."""

from __future__ import annotations

import asyncpg
import pytest

from ilektron_common.settings import Settings
from ilektron_db.testing import alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

TABLES = {
    "operators", "brands", "locations", "evses", "connectors", "tariffs",
    "tariff_price_components", "connector_tariffs", "sync_runs", "status_events",
    "operator_heartbeats", "data_quality_issues", "contact_messages", "vehicles",
    "handover_points",
}  # fmt: skip


@pytest.fixture(scope="module")
async def scratch() -> Settings:
    settings = make_test_settings("ilektron_migrations_test")
    try:
        await recreate_database(settings)
    except OSError as exc:
        pytest.skip(f"Postgres on :{settings.postgres_port} is not reachable ({exc}); make up")
    return settings


async def _tables(settings: Settings) -> set[str]:
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
    )
    try:
        rows = await conn.fetch(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relispartition"
        )
        return {r["relname"] for r in rows}
    finally:
        await conn.close()


async def _partitions(settings: Settings) -> dict[str, str]:
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
    )
    try:
        await conn.execute("SET TIME ZONE 'UTC'")
        rows = await conn.fetch(
            "SELECT c.relname, pg_get_expr(c.relpartbound, c.oid) AS bound"
            " FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid"
            " WHERE i.inhparent = 'status_events'::regclass ORDER BY 1"
        )
        return {r["relname"]: r["bound"] for r in rows}
    finally:
        await conn.close()


async def test_upgrade_check_downgrade_upgrade(scratch: Settings) -> None:
    alembic(scratch, "upgrade", "head")
    assert await _tables(scratch) >= TABLES

    # The models and the hand-written migration agree.
    check = alembic(scratch, "check")
    assert "No new upgrade operations detected" in check.stdout + check.stderr

    alembic(scratch, "downgrade", "0001")
    assert await _tables(scratch) & TABLES == set()

    alembic(scratch, "upgrade", "head")
    assert await _tables(scratch) >= TABLES


async def test_status_events_has_this_and_next_month(scratch: Settings) -> None:
    alembic(scratch, "upgrade", "head")
    parts = await _partitions(scratch)
    assert len(parts) == 2
    for name, bound in parts.items():
        year, month = int(name[-7:-3]), int(name[-2:])
        nxt = (year + month // 12, month % 12 + 1)
        assert bound == (
            f"FOR VALUES FROM ('{year}-{month:02d}-01 00:00:00+00')"
            f" TO ('{nxt[0]}-{nxt[1]:02d}-01 00:00:00+00')"
        )
