"""Worker entry point.

Runs the scheduler and exposes ``/metrics`` on the metrics port (8713, loopback
only). Jobs are registered by ``register_jobs``; Φ1 adds the MYFAH collector there.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import time

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from prometheus_client import Gauge, start_http_server

from ilektron_common.logging import configure_logging
from ilektron_common.settings import get_settings

log = logging.getLogger("ilektron_worker")

HEARTBEAT = Gauge("ilektron_worker_heartbeat_timestamp", "Last scheduler heartbeat (unix time)")


def _heartbeat() -> None:
    HEARTBEAT.set(time.time())


def register_jobs(scheduler: AsyncIOScheduler) -> None:
    scheduler.add_job(_heartbeat, "interval", seconds=30, id="heartbeat")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.secret_values())
    start_http_server(settings.worker_metrics_port, addr=settings.worker_metrics_host)

    scheduler = AsyncIOScheduler(timezone="UTC")
    register_jobs(scheduler)
    _heartbeat()
    scheduler.start()
    log.info("worker started", extra={"jobs": [j.id for j in scheduler.get_jobs()]})

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()
    scheduler.shutdown(wait=True)
    log.info("worker stopped")


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
