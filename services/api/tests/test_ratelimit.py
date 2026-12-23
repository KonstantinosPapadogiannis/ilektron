"""Rate limiting (ADR 0015) without the stack: client keys, windows, a Redis that fails."""

from __future__ import annotations

import asyncio
import socket
import time
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient

from ilektron_api.main import create_app
from ilektron_api.ratelimit import client_bucket, client_id, window
from ilektron_common.settings import Settings

# A minute boundary: epoch seconds are a multiple of 60 on every UTC minute.
MINUTE = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("host", "bucket"),
    [
        ("203.0.113.5", "203.0.113.5"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:ffff::1", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.5", "203.0.113.5"),
        ("testclient", "testclient"),
        ("", ""),
    ],
    ids=["ipv4", "ipv6", "ipv6-same-64", "ipv4-mapped", "not-an-ip", "no-client"],
)
def test_client_bucket(host: str, bucket: str) -> None:
    assert client_bucket(host) == bucket


def test_client_id_is_keyed_and_never_contains_the_address() -> None:
    key = b"k" * 32
    ident = client_id("203.0.113.5", key)
    assert "203.0.113.5" not in ident
    assert ident == client_id("203.0.113.5", key)
    assert ident != client_id("203.0.113.6", key)
    # Unkeyed, a hash of an IPv4 address is reversed by trying all 2**32 of them.
    assert ident != client_id("203.0.113.5", b"j" * 32)


@pytest.mark.parametrize(
    ("offset_s", "seconds_left"),
    [(0, 60), (45, 15), (45.3, 15), (59.9, 1)],
)
def test_seconds_left_in_the_window(offset_s: float, seconds_left: int) -> None:
    assert window(MINUTE + timedelta(seconds=offset_s), 60)[1] == seconds_left


def test_windows_change_on_the_minute() -> None:
    first, _ = window(MINUTE, 60)
    assert window(MINUTE + timedelta(seconds=59.999), 60)[0] == first
    assert window(MINUTE + timedelta(seconds=60), 60)[0] == first + 1


async def _get_sources(redis_url: str) -> tuple[int, float]:
    app = create_app(Settings(env="test", redis_url=redis_url, _env_file=None))  # type: ignore[call-arg]
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            started = time.perf_counter()
            r = await c.get("/v1/sources")
            return r.status_code, time.perf_counter() - started


async def test_requests_are_served_when_redis_refuses_connections() -> None:
    status, _ = await _get_sources("redis://127.0.0.1:1/0")
    assert status == 200


@asynccontextmanager
async def _redis_that_never_replies() -> AsyncIterator[str]:
    """Accepts the connection and never answers a command (the read timeout's case)."""

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    try:
        yield f"redis://127.0.0.1:{server.sockets[0].getsockname()[1]}/0"
    finally:
        server.close()


@asynccontextmanager
async def _redis_that_never_accepts() -> AsyncIterator[str]:
    """A listener whose accept queue is full: the kernel drops new SYNs, so connect()
    hangs (the connect timeout's case), with no packet leaving the machine."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(0)
    port = listener.getsockname()[1]
    queued = socket.create_connection(("127.0.0.1", port))
    await asyncio.sleep(0.05)
    try:
        yield f"redis://127.0.0.1:{port}/0"
    finally:
        queued.close()
        listener.close()


@pytest.mark.parametrize(
    "hung_redis",
    [_redis_that_never_replies, _redis_that_never_accepts],
    ids=["no-reply", "no-connect"],
)
async def test_a_hung_redis_holds_a_request_back_for_under_a_second(
    hung_redis: Callable[[], AbstractAsyncContextManager[str]],
) -> None:
    async with hung_redis() as url:
        status, elapsed = await _get_sources(url)
    assert status == 200
    assert elapsed < 1.0
