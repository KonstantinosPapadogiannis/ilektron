"""One fetch-and-swap pass of a MYFAH feed (plan Φ1-T3): the piece the scheduler and
``make sync-once`` both call.

``sync_feed`` does the conditional GET, then — only on a ``200`` — parses and swaps.
Every outcome (``ok``, ``not_modified``, ``rejected``, ``failed``) ends up as exactly one
``sync_runs`` row, written by the fetch/swap calls below; this module adds nothing to
that table directly. It also updates the three Prometheus metrics (N2/ADR 0006): a
success timestamp per feed, a duration histogram, and an error counter.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
from prometheus_client import Counter, Gauge, Histogram
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_worker.brands import BrandRule
from ilektron_worker.collector.fetch import FetchError, fetch_feed, last_validators
from ilektron_worker.collector.swap import (
    SwapResult,
    record_failed_run,
    record_not_modified_run,
    swap_dynamic,
    swap_static,
)
from ilektron_worker.ocpi.parse import FeedError, FeedKind, parse_dynamic, parse_static

LAST_SUCCESS = Gauge(
    "ilektron_sync_last_success_timestamp",
    "Unix time of the last sync_runs row with outcome ok or not_modified, per feed.",
    ["feed"],
)
DURATION = Histogram(
    "ilektron_sync_duration_seconds",
    "Time from the start of the GET to the end of the swap (or the 304), per feed.",
    ["feed"],
)
ERRORS = Counter(
    "ilektron_sync_errors_total",
    "Sync attempts that ended as failed or rejected, per feed.",
    ["feed"],
)

_MYFAH_BASE = "https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO"
STATIC_URL = f"{_MYFAH_BASE}.static.data.latest.json.zip"
DYNAMIC_URL = f"{_MYFAH_BASE}.dynamic.data.latest.json.zip"
FEED_URLS: dict[FeedKind, str] = {"static": STATIC_URL, "dynamic": DYNAMIC_URL}


async def sync_feed(
    engine: AsyncEngine,
    client: httpx.AsyncClient,
    feed: FeedKind,
    *,
    url: str | None = None,
    test_location_ids: frozenset[str] = frozenset(),
    brand_rules: tuple[BrandRule, ...] = (),
) -> SwapResult:
    """Fetch ``feed`` with a conditional GET; parse and swap it only if it changed.

    Always writes exactly one ``sync_runs`` row and updates the Prometheus metrics
    before returning. Never raises: a fetch/parse failure comes back as a ``SwapResult``
    with ``outcome="failed"``, same as a swap failure already does.
    """
    started_at = datetime.now(UTC)
    started = time.perf_counter()

    try:
        validators = await last_validators(engine, feed)
        fetched = await fetch_feed(client, url or FEED_URLS[feed], feed, validators)
    except FetchError as exc:
        run_id = await record_failed_run(engine, feed, exc, started_at=started_at, started=started)
        ERRORS.labels(feed).inc()
        DURATION.labels(feed).observe(time.perf_counter() - started)
        return SwapResult(run_id, "failed", {}, str(exc))

    if fetched.not_modified:
        run_id = await record_not_modified_run(
            engine, feed, started_at=started_at, fetch=fetched.info, started=started
        )
        LAST_SUCCESS.labels(feed).set(time.time())
        DURATION.labels(feed).observe(time.perf_counter() - started)
        return SwapResult(run_id, "not_modified", {})

    try:
        if feed == "dynamic":
            result = await swap_dynamic(
                engine, parse_dynamic(fetched.body), started_at=started_at, fetch=fetched.info
            )
        else:
            result = await swap_static(
                engine,
                parse_static(fetched.body),
                test_location_ids=test_location_ids,
                brand_rules=brand_rules,
                started_at=started_at,
                fetch=fetched.info,
            )
    except FeedError as exc:
        run_id = await record_failed_run(
            engine, feed, exc, started_at=started_at, fetch=fetched.info, started=started
        )
        ERRORS.labels(feed).inc()
        DURATION.labels(feed).observe(time.perf_counter() - started)
        return SwapResult(run_id, "failed", {}, str(exc))

    DURATION.labels(feed).observe(time.perf_counter() - started)
    if result.outcome == "ok":
        LAST_SUCCESS.labels(feed).set(time.time())
    else:
        ERRORS.labels(feed).inc()
    return result
