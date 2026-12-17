"""Fetch a MYFAH file over HTTP with a conditional GET (plan Φ1-T3, ADR 0006).

This module does one GET and returns; it never sleeps, retries or decides how often to
call — that is the scheduler's job, which reads ``cache-control: max-age`` off the last
response (``FetchResult.max_age_seconds``) and respects it.

Each feed carries its own validator forward: before a GET, ``last_validators`` reads the
``etag``/``last_modified`` of that feed's last ``ok`` row in ``sync_runs`` (a run swapped
into the database, not merely fetched), and sends them back as request headers. A ``304``
means the file has not changed since that run; nothing is parsed or swapped, and the
caller writes only a ``not_modified`` row with the ``304``'s own ``etag`` (the server does
not always repeat ``last-modified`` on a 304). A ``200`` returns the bytes for the caller
to parse and swap. Anything else — timeout, connection error, non-2xx/304/404/406/410/429/
5xx status, or a body over the size cap — raises ``FetchError`` for the caller to record as
a ``failed`` run; the database keeps whatever it last swapped.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.collector.swap import FetchInfo
from ilektron_worker.ocpi.parse import FeedKind

USER_AGENT = "IlektronCollector/1 (+https://github.com/ilektron; MYFAH OCPI sync)"
# The files are ~40 MB unzipped; the zip itself is well under this. Anything far above
# is not the registry, so stop reading rather than buffer an unbounded body.
MAX_RESPONSE_BYTES = 64 * 1024 * 1024
DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=10.0)
# Fallback when a feed has no prior ok run and the server sends no cache-control.
DEFAULT_MAX_AGE_SECONDS = 300


class FetchError(Exception):
    """The GET could not be completed, or the response cannot be trusted."""


@dataclass(frozen=True)
class Validators:
    etag: str | None
    last_modified: datetime | None


@dataclass(frozen=True)
class FetchResult:
    """A ``200`` with a body to parse, or a ``304`` with nothing to do."""

    info: FetchInfo
    not_modified: bool
    body: bytes = b""
    max_age_seconds: int | None = None


async def last_validators(engine: AsyncEngine, feed: FeedKind) -> Validators:
    """The ``etag``/``last_modified`` of ``feed``'s last ``ok`` run, or neither."""
    async with driver_connection(engine) as conn:
        row = await conn.fetchrow(
            "SELECT etag, last_modified FROM sync_runs"
            " WHERE feed = $1 AND outcome = 'ok' ORDER BY started_at DESC LIMIT 1",
            feed,
        )
    if row is None:
        return Validators(None, None)
    return Validators(row["etag"], row["last_modified"])


def _max_age(headers: httpx.Headers) -> int | None:
    cache_control = headers.get("cache-control", "")
    for part in cache_control.split(","):
        name, _, value = part.strip().partition("=")
        if name == "max-age" and value.strip().isdigit():
            return int(value.strip())
    return None


async def fetch_feed(
    client: httpx.AsyncClient,
    url: str,
    feed: FeedKind,
    validators: Validators,
) -> FetchResult:
    """One conditional GET of ``url``. Raises ``FetchError`` on anything untrustworthy."""
    # No Accept header: the registry's IIS server answers 406 to an Accept it does not
    # like, and parse.py already handles either a zip or a bare JSON body regardless.
    headers = {"User-Agent": USER_AGENT}
    if validators.etag:
        headers["If-None-Match"] = validators.etag
    if validators.last_modified:
        headers["If-Modified-Since"] = validators.last_modified.strftime(
            "%a, %d %b %Y %H:%M:%S GMT"
        )

    try:
        response = await client.get(url, headers=headers, timeout=DEFAULT_TIMEOUT)
    except httpx.TimeoutException as exc:
        raise FetchError(f"{feed}: timed out fetching {url}") from exc
    except httpx.HTTPError as exc:
        raise FetchError(f"{feed}: network error fetching {url}: {exc}") from exc

    etag = response.headers.get("etag")
    last_modified_header = response.headers.get("last-modified")
    parsed_last_modified = _http_date(last_modified_header) if last_modified_header else None
    max_age = _max_age(response.headers)

    if response.status_code == 304:
        info = FetchInfo(http_status=304, etag=etag or validators.etag, last_modified=None)
        await response.aclose()
        return FetchResult(info, not_modified=True, max_age_seconds=max_age)

    if response.status_code != 200:
        body_preview = (await response.aread())[:200]
        await response.aclose()
        raise FetchError(
            f"{feed}: unexpected status {response.status_code} from {url}: {body_preview!r}"
        )

    content_length = response.headers.get("content-length")
    if content_length and int(content_length) > MAX_RESPONSE_BYTES:
        await response.aclose()
        raise FetchError(
            f"{feed}: content-length {content_length} exceeds the {MAX_RESPONSE_BYTES} cap"
        )

    chunks: list[bytes] = []
    total = 0
    async for chunk in response.aiter_bytes():
        total += len(chunk)
        if total > MAX_RESPONSE_BYTES:
            await response.aclose()
            raise FetchError(f"{feed}: body exceeded the {MAX_RESPONSE_BYTES} cap while streaming")
        chunks.append(chunk)
    body = b"".join(chunks)

    info = FetchInfo(http_status=200, etag=etag, last_modified=parsed_last_modified, bytes=total)
    return FetchResult(info, not_modified=False, body=body, max_age_seconds=max_age)


def _http_date(value: str) -> datetime | None:
    """Parse an RFC 7231 HTTP-date (the only form MYFAH sends: IMF-fixdate)."""
    try:
        parsed = datetime.strptime(value, "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=UTC)
    except ValueError:
        return None
    return parsed


def seconds_since(moment: datetime | None) -> float:
    if moment is None:
        return float("inf")
    return (datetime.now(UTC) - moment).total_seconds()
