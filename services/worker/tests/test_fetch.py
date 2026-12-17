"""Unit tests of the conditional GET (``collector/fetch.py``), against httpx.MockTransport —
no real network, no database. ``last_validators`` is covered in ``test_sync_integration.py``,
since it needs ``sync_runs`` rows to read.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from ilektron_worker.collector.fetch import (
    FetchError,
    Validators,
    _http_date,
    _max_age,
    fetch_feed,
)

URL = "https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.static.data.latest.json.zip"
NO_VALIDATORS = Validators(None, None)


def _client(handler: httpx.MockTransport) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=handler)


async def test_200_returns_body_and_parses_validators() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "etag": '"abc123"',
                "last-modified": "Thu, 17 Dec 2026 02:38:03 GMT",
                "cache-control": "public,max-age=300",
            },
            content=b"the-body",
        )

    async with _client(httpx.MockTransport(handle)) as client:
        result = await fetch_feed(client, URL, "static", NO_VALIDATORS)

    assert not result.not_modified
    assert result.body == b"the-body"
    assert result.info.http_status == 200
    assert result.info.etag == '"abc123"'
    assert result.info.last_modified == datetime(2026, 12, 17, 2, 38, 3, tzinfo=UTC)
    assert result.info.bytes == len(b"the-body")
    assert result.max_age_seconds == 300


async def test_200_sends_no_conditional_headers_without_prior_validators() -> None:
    seen: dict[str, str] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen.update(request.headers)
        return httpx.Response(200, content=b"x")

    async with _client(httpx.MockTransport(handle)) as client:
        await fetch_feed(client, URL, "static", NO_VALIDATORS)

    assert "if-none-match" not in seen
    assert "if-modified-since" not in seen
    assert seen["user-agent"].startswith("IlektronCollector/")


async def test_304_sends_both_conditional_headers_and_returns_no_body() -> None:
    seen: dict[str, str] = {}
    validators = Validators('"abc123"', datetime(2026, 12, 17, 2, 38, 3, tzinfo=UTC))

    def handle(request: httpx.Request) -> httpx.Response:
        seen.update(request.headers)
        return httpx.Response(304, headers={"etag": '"abc123"'})

    async with _client(httpx.MockTransport(handle)) as client:
        result = await fetch_feed(client, URL, "static", validators)

    assert seen["if-none-match"] == '"abc123"'
    assert seen["if-modified-since"] == "Thu, 17 Dec 2026 02:38:03 GMT"
    assert result.not_modified
    assert result.body == b""
    assert result.info.http_status == 304
    assert result.info.etag == '"abc123"'
    assert result.info.last_modified is None


async def test_304_falls_back_to_the_prior_etag_if_absent_on_the_response() -> None:
    validators = Validators('"abc123"', None)

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(304)  # the server does not always repeat the etag

    async with _client(httpx.MockTransport(handle)) as client:
        result = await fetch_feed(client, URL, "static", validators)

    assert result.info.etag == '"abc123"'


@pytest.mark.parametrize("status", [404, 406, 410, 429, 500, 503])
async def test_unexpected_status_raises_fetch_error(status: int) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=b"error body")

    async with _client(httpx.MockTransport(handle)) as client:
        with pytest.raises(FetchError, match=str(status)):
            await fetch_feed(client, URL, "static", NO_VALIDATORS)


async def test_timeout_raises_fetch_error() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    async with _client(httpx.MockTransport(handle)) as client:
        with pytest.raises(FetchError, match="timed out"):
            await fetch_feed(client, URL, "static", NO_VALIDATORS)


async def test_connection_error_raises_fetch_error() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    async with _client(httpx.MockTransport(handle)) as client:
        with pytest.raises(FetchError, match="network error"):
            await fetch_feed(client, URL, "static", NO_VALIDATORS)


async def test_content_length_over_cap_raises_before_reading_body() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-length": str(10**9)}, content=b"short-body")

    async with _client(httpx.MockTransport(handle)) as client:
        with pytest.raises(FetchError, match="exceeds"):
            await fetch_feed(client, URL, "static", NO_VALIDATORS)


async def test_body_over_cap_raises_while_streaming_without_content_length() -> None:
    # No content-length, but the body itself is huge: fetch_feed must stop reading
    # once the streamed total crosses the cap rather than buffering it all first.
    async def chunks() -> AsyncIterator[bytes]:
        chunk = b"0" * (1024 * 1024)
        for _ in range(80):
            yield chunk

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=chunks())

    async with _client(httpx.MockTransport(handle)) as client:
        with pytest.raises(FetchError, match="cap"):
            await fetch_feed(client, URL, "static", NO_VALIDATORS)


def test_max_age_parses_the_directive() -> None:
    headers = httpx.Headers({"cache-control": "public,max-age=300"})
    assert _max_age(headers) == 300


def test_max_age_is_none_when_absent_or_unparseable() -> None:
    assert _max_age(httpx.Headers({})) is None
    assert _max_age(httpx.Headers({"cache-control": "no-store"})) is None
    assert _max_age(httpx.Headers({"cache-control": "max-age=soon"})) is None


def test_http_date_parses_imf_fixdate() -> None:
    assert _http_date("Thu, 17 Dec 2026 02:38:03 GMT") == datetime(
        2026, 12, 17, 2, 38, 3, tzinfo=UTC
    )


def test_http_date_returns_none_for_garbage() -> None:
    assert _http_date("not a date") is None
