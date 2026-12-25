"""Helpers for integration tests against the stack's Postgres (``make up``, :5442).

Tests never touch the dev database: they use ``ilektron_test`` on the same server,
dropped and created again once per test session, and migrated with the real Alembic
scripts in a subprocess (``env.py`` runs its own event loop).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import asyncpg
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_common.settings import Settings
from ilektron_db.models.quality import POSITION_DOUBT
from ilektron_db.session import driver_connection

TEST_DATABASE = "ilektron_test"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

# Every data table, children first, for TRUNCATE between tests.
DATA_TABLES = (
    "contact_messages",
    "status_events",
    "operator_heartbeats",
    "data_quality_issues",
    "connector_tariffs",
    "tariff_price_components",
    "tariffs",
    "connectors",
    "evses",
    "locations",
    "brands",
    "operators",
    "sync_runs",
    "vehicles",
    "handover_points",
)


def make_test_settings(database: str = TEST_DATABASE) -> Settings:
    return Settings(env="test", postgres_db=database)


def _dsn(settings: Settings, database: str) -> str:
    return (
        f"postgresql://{settings.postgres_user}@{settings.postgres_host}:"
        f"{settings.postgres_port}/{database}"
    )


async def recreate_database(settings: Settings) -> None:
    """Drop and create ``settings.postgres_db``; refuses any name but a test one."""
    name = settings.postgres_db
    if not name.endswith("_test"):
        raise ValueError(f"refusing to recreate {name!r}: not a test database")
    conn = await asyncpg.connect(
        _dsn(settings, "postgres"), password=settings.postgres_password.get_secret_value()
    )
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()


def alembic(settings: Settings, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ``alembic <args>`` against ``settings.postgres_db``; raises on failure."""
    env = os.environ | {"ILEKTRON_POSTGRES_DB": settings.postgres_db}
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


async def seed_doubt(
    engine: AsyncEngine, location_id: str, kind: str = POSITION_DOUBT, *, resolved: bool = False
) -> None:
    """A hand-checked doubt on a location, open or resolved, as the worker writes it from
    ``config/position_doubts.yaml`` (ADR 0033)."""
    async with driver_connection(engine) as conn:
        await conn.execute(
            "INSERT INTO data_quality_issues (kind, severity, entity_type, entity_id, resolved_at)"
            " VALUES ($1, $2, 'location', $3, CASE WHEN $4 THEN now() END)",
            kind,
            "warning" if kind == POSITION_DOUBT else "info",
            location_id,
            resolved,
        )
