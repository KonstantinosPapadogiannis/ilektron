"""``sync_feed`` against the real schema (``make up``, Postgres on :5442): fetch, parse
and swap wired together, with the HTTP side mocked (``httpx.MockTransport``) so the test
needs no network while still exercising the real conditional-GET round trip against
``sync_runs``. The MYFAH files themselves are covered by ``test_swap_integration.py``;
here the point is what each HTTP outcome does to the database.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.collector.fetch import last_validators
from ilektron_worker.collector.sync import sync_feed

pytestmark = pytest.mark.integration

FIXTURES = Path(__file__).parent / "fixtures" / "myfah"
RAW_STATIC: dict[str, Any] = json.loads((FIXTURES / "static.json").read_text("utf-8-sig"))
URL = "https://example.invalid/static.zip"
ETAG = '"snapshot-1"'
LAST_MODIFIED = "Thu, 17 Dec 2026 02:38:03 GMT"


def _static_bytes() -> bytes:
    return json.dumps(copy.deepcopy(RAW_STATIC), ensure_ascii=False).encode()


def _client(handle: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handle))


async def _sync_runs(engine: AsyncEngine) -> list[dict[str, Any]]:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT feed, outcome, http_status, etag, error FROM sync_runs ORDER BY id"
        )
        return [dict(r) for r in rows]


async def test_first_pass_200_swaps_and_records_ok(engine: AsyncEngine) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"etag": ETAG, "last-modified": LAST_MODIFIED},
            content=_static_bytes(),
        )

    async with _client(handle) as client:
        result = await sync_feed(engine, client, "static", url=URL)

    assert result.outcome == "ok"
    runs = await _sync_runs(engine)
    assert runs == [
        {"feed": "static", "outcome": "ok", "http_status": 200, "etag": ETAG, "error": None}
    ]
    async with driver_connection(engine) as conn:
        assert await conn.fetchval("SELECT count(*) FROM locations") == 17


async def test_second_pass_sends_etag_and_304_writes_nothing_but_the_run(
    engine: AsyncEngine,
) -> None:
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200,
                headers={"etag": ETAG, "last-modified": LAST_MODIFIED},
                content=_static_bytes(),
            )
        return httpx.Response(304, headers={"etag": ETAG})

    async with _client(handle) as client:
        first = await sync_feed(engine, client, "static", url=URL)
        async with driver_connection(engine) as conn:
            before = await conn.fetchval("SELECT count(*) FROM locations")
        second = await sync_feed(engine, client, "static", url=URL)
        async with driver_connection(engine) as conn:
            after = await conn.fetchval("SELECT count(*) FROM locations")

    assert first.outcome == "ok"
    assert second.outcome == "not_modified"
    assert after == before  # the second pass touched no data tables at all

    assert calls[1].headers["if-none-match"] == ETAG
    assert calls[1].headers["if-modified-since"] == LAST_MODIFIED

    runs = await _sync_runs(engine)
    assert [r["outcome"] for r in runs] == ["ok", "not_modified"]
    assert runs[1]["http_status"] == 304
    assert runs[1]["etag"] == ETAG


async def test_304_after_rejected_still_conditions_on_the_last_ok_etag(
    engine: AsyncEngine,
) -> None:
    """An in-between rejected/failed run must not become the new validator baseline:
    the next GET still conditions on the last *ok* run, per ``last_validators``."""

    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200, headers={"etag": ETAG, "last-modified": LAST_MODIFIED}, content=_static_bytes()
            )
        if len(calls) == 2:
            return httpx.Response(500, content=b"boom")
        return httpx.Response(304, headers={"etag": ETAG})

    async with _client(handle) as client:
        first = await sync_feed(engine, client, "static", url=URL)
        second = await sync_feed(engine, client, "static", url=URL)
        third = await sync_feed(engine, client, "static", url=URL)

    assert first.outcome == "ok"
    assert second.outcome == "failed"
    assert third.outcome == "not_modified"
    assert calls[2].headers["if-none-match"] == ETAG  # not the failed run's (empty) etag


async def test_truncated_zip_is_recorded_as_failed_and_keeps_the_last_good_data(
    engine: AsyncEngine,
) -> None:
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200, headers={"etag": ETAG, "last-modified": LAST_MODIFIED}, content=_static_bytes()
            )
        return httpx.Response(200, headers={"etag": '"bad"'}, content=b"PK\x03\x04not-a-real-zip")

    async with _client(handle) as client:
        good = await sync_feed(engine, client, "static", url=URL)
        async with driver_connection(engine) as conn:
            before = await conn.fetchval("SELECT count(*) FROM locations")
        bad = await sync_feed(engine, client, "static", url=URL)
        async with driver_connection(engine) as conn:
            after = await conn.fetchval("SELECT count(*) FROM locations")

    assert good.outcome == "ok"
    assert bad.outcome == "failed"
    assert bad.error is not None
    assert after == before  # the last good swap is untouched

    runs = await _sync_runs(engine)
    assert [r["outcome"] for r in runs] == ["ok", "failed"]
    assert runs[1]["error"] is not None


async def test_5xx_is_recorded_as_failed_without_touching_the_database(
    engine: AsyncEngine,
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=b"maintenance")

    async with _client(handle) as client:
        result = await sync_feed(engine, client, "static", url=URL)

    assert result.outcome == "failed"
    async with driver_connection(engine) as conn:
        assert await conn.fetchval("SELECT count(*) FROM locations") == 0
    runs = await _sync_runs(engine)
    assert len(runs) == 1
    error = runs[0].pop("error")
    assert runs[0] == {"feed": "static", "outcome": "failed", "http_status": None, "etag": None}
    assert error is not None and "503" in error


async def test_timeout_is_recorded_as_failed(engine: AsyncEngine) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    async with _client(handle) as client:
        result = await sync_feed(engine, client, "static", url=URL)

    assert result.outcome == "failed"
    runs = await _sync_runs(engine)
    assert runs[0]["outcome"] == "failed"
    assert "timed out" in (runs[0]["error"] or "")


async def test_last_validators_reads_back_the_prior_ok_run(engine: AsyncEngine) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"etag": ETAG, "last-modified": LAST_MODIFIED}, content=_static_bytes()
        )

    async with _client(handle) as client:
        await sync_feed(engine, client, "static", url=URL)

    validators = await last_validators(engine, "static")
    assert validators.etag == ETAG
    assert validators.last_modified is not None
