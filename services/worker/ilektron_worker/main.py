"""Worker entry point.

Runs the scheduler and exposes ``/metrics`` on the metrics port (8713, loopback
only). Jobs are registered by ``register_jobs``: the heartbeat, the MYFAH sync jobs of
Φ1-T3 — dynamic every 5 minutes (N2), static on startup and then hourly (ADR 0006) — and
the daily ``status_events`` partition maintenance of Φ1-T4 (decision 12). The vehicle
catalogue (Φ4-T1, ADR 0022) is imported once on startup, after both feeds; its source is
frozen, so it has no interval job, and a failure leaves the rows as they were. The handover
points (Φ4-T2, ADR 0025) are loaded from ``config/handover_points.yaml`` first of all, the
same way: once, and never fatal. The hand-checked position doubts of
``config/position_doubts.yaml`` (ADR 0033) are reconciled after every static sync, whatever
its outcome, since only that sync changes a location's point or address; a bad file stops
the worker at startup, a failed reconcile does not. Each job has
``max_instances=1``, so a slow run is skipped rather than overlapped (the swap's own
advisory lock would also serialize the sync jobs, but skipping avoids a backlog of
waiting GETs); ``coalesce=True`` collapses any missed firings into one.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from prometheus_client import Gauge, start_http_server
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_common.logging import configure_logging
from ilektron_common.settings import get_settings
from ilektron_db.session import make_engine
from ilektron_worker.brands import BrandRule, load_brand_rules
from ilektron_worker.collector.retention import ensure_partitions
from ilektron_worker.collector.sync import sync_feed
from ilektron_worker.exclusions import load_test_location_ids
from ilektron_worker.handover_points import load_handover_points, write_handover_points
from ilektron_worker.ocpi.parse import FeedKind
from ilektron_worker.position_doubts import (
    PositionDoubt,
    load_position_doubts,
    reconcile_position_doubts,
)
from ilektron_worker.vehicles_import import import_vehicles

log = logging.getLogger("ilektron_worker")

HEARTBEAT = Gauge("ilektron_worker_heartbeat_timestamp", "Last scheduler heartbeat (unix time)")


def _heartbeat() -> None:
    HEARTBEAT.set(time.time())


async def _run_sync(
    engine: AsyncEngine,
    client: httpx.AsyncClient,
    feed: FeedKind,
    test_location_ids: frozenset[str],
    brand_rules: tuple[BrandRule, ...] = (),
    position_doubts: tuple[PositionDoubt, ...] = (),
) -> None:
    result = await sync_feed(
        engine, client, feed, test_location_ids=test_location_ids, brand_rules=brand_rules
    )
    log.info(
        "sync run",
        extra={"feed": feed, "outcome": result.outcome, "run_id": result.run_id},
    )
    if feed == "static":
        await _run_position_doubts(engine, position_doubts)


async def _run_position_doubts(engine: AsyncEngine, doubts: tuple[PositionDoubt, ...]) -> None:
    try:
        counts = await reconcile_position_doubts(engine, doubts, now=datetime.now(UTC))
    except Exception:
        # Never fatal: the open issues stay as they were until the next static sync.
        log.exception("position doubts reconcile failed")
        return
    log.info("position doubts", extra=counts)


async def _run_handover_points(engine: AsyncEngine, config_dir: Path) -> None:
    try:
        rows = load_handover_points(config_dir / "handover_points.yaml")
        deleted = await write_handover_points(engine, rows)
    except Exception:
        # Never fatal: the board keeps the points it had and the worker carries on.
        log.exception("handover points load failed")
        return
    log.info("handover points", extra={"written": len(rows), "deleted": deleted})


async def _run_vehicles_import(
    engine: AsyncEngine, client: httpx.AsyncClient, config_dir: Path
) -> None:
    try:
        report = await import_vehicles(
            engine,
            client,
            extra_path=config_dir / "vehicles_extra.yaml",
            corrections_path=config_dir / "vehicles_corrections.yaml",
        )
    except Exception:
        # Never fatal: the catalogue keeps its last good rows and the worker carries on.
        log.exception("vehicles import failed")
        return
    log.info("vehicles import", extra=report.counts())


async def _run_retention(engine: AsyncEngine) -> None:
    counts = await ensure_partitions(engine, now=datetime.now(UTC))
    log.info("partition maintenance", extra=counts)


def register_jobs(
    scheduler: AsyncIOScheduler,
    *,
    engine: AsyncEngine | None = None,
    client: httpx.AsyncClient | None = None,
    test_location_ids: frozenset[str] = frozenset(),
    brand_rules: tuple[BrandRule, ...] = (),
    position_doubts: tuple[PositionDoubt, ...] = (),
) -> None:
    scheduler.add_job(_heartbeat, "interval", seconds=30, id="heartbeat")
    if engine is None or client is None:
        # Collector jobs need a live engine/client; tests that only check the
        # heartbeat (test_scheduler.py) call register_jobs() without them.
        return
    # Both intervals fire for the first time one period out; main() does the startup
    # fetch of each feed itself, once, before the scheduler starts (see there).
    scheduler.add_job(
        _run_sync,
        "interval",
        seconds=300,
        id="sync-dynamic",
        args=(engine, client, "dynamic", test_location_ids, brand_rules, ()),
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        _run_sync,
        "interval",
        hours=1,
        id="sync-static",
        args=(engine, client, "static", test_location_ids, brand_rules, position_doubts),
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        _run_retention,
        "interval",
        hours=24,
        id="retention",
        args=(engine,),
        max_instances=1,
        coalesce=True,
    )


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.secret_values())
    start_http_server(settings.worker_metrics_port, addr=settings.worker_metrics_host)

    engine = make_engine(settings)
    client = httpx.AsyncClient()
    test_location_ids = load_test_location_ids(settings.config_dir / "exclusions.yaml")
    brand_rules = load_brand_rules(settings.config_dir / "brands.yaml")
    position_doubts = load_position_doubts(settings.config_dir / "position_doubts.yaml")

    scheduler = AsyncIOScheduler(timezone="UTC")
    register_jobs(
        scheduler,
        engine=engine,
        client=client,
        test_location_ids=test_location_ids,
        brand_rules=brand_rules,
        position_doubts=position_doubts,
    )
    _heartbeat()
    # Both feeds once before the scheduler starts (ADR 0006: static on startup; dynamic
    # gets the same courtesy so there is live data immediately rather than after 5 min).
    # The interval jobs then fire for the first time one full period after this. The
    # handover points go first: a local file, written in milliseconds.
    await _run_handover_points(engine, settings.config_dir)
    await _run_sync(engine, client, "static", test_location_ids, brand_rules, position_doubts)
    await _run_sync(engine, client, "dynamic", test_location_ids, brand_rules)
    await _run_vehicles_import(engine, client, settings.config_dir)
    scheduler.start()
    log.info("worker started", extra={"jobs": [j.id for j in scheduler.get_jobs()]})

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()
    scheduler.shutdown(wait=True)
    await client.aclose()
    await engine.dispose()
    log.info("worker stopped")


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
