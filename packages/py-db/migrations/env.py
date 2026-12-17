"""Alembic environment: async engine, URL from Settings (never from alembic.ini)."""

from __future__ import annotations

import asyncio
import re
from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from ilektron_common.settings import get_settings
from ilektron_db.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Tables that exist in the database but are not ours to diff: PostGIS's own, and the
# monthly partitions of status_events (created by migrations and the worker, not mapped).
_FOREIGN_TABLES = frozenset({"spatial_ref_sys"})
_PARTITION = re.compile(r"^status_events_\d{4}_\d{2}$")


def include_object(
    obj: Any, name: str | None, type_: str, reflected: bool, compare_to: Any
) -> bool:
    if type_ == "table" and name is not None and reflected and compare_to is None:
        return name not in _FOREIGN_TABLES and not _PARTITION.match(name)
    return True


def _do_run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_schemas=False,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_async() -> None:
    engine = create_async_engine(get_settings().database_url, hide_parameters=True)
    async with engine.connect() as connection:
        await connection.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("offline migrations are not supported; run against a database")

asyncio.run(_run_async())
