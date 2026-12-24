"""The MET Norway client: what it sends and how it fails (ADR 0029)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from ilektron_api.weather.client import (
    USER_AGENT,
    MetClient,
    WeatherUnavailable,
    parse_compact,
    round_coord,
)

FIXTURE = Path(__file__).parent.parent / "fixtures" / "met" / "compact-athens.json"
ENDPOINT = "https://api.met.no/weatherapi/locationforecast/2.0/compact"


@pytest.mark.parametrize(
    ("value", "rounded"),
    [(37.97534, 37.98), (23.7349, 23.73), (37.975, 37.98), (-0.005, -0.01), (40.0, 40.0)],
)
def test_coordinates_are_rounded_to_two_decimals(value: float, rounded: float) -> None:
    assert round_coord(value) == rounded


def test_user_agent_names_the_app_and_the_repo_and_no_email() -> None:
    assert USER_AGENT.startswith("ilektron/")
    assert USER_AGENT.endswith(" https://github.com/KonstantinosPapadogiannis/ilektron")
    assert "@" not in USER_AGENT


def _client(handler: httpx.MockTransport) -> MetClient:
    return MetClient(httpx.AsyncClient(transport=handler), ENDPOINT, timeout_s=2.0)


async def test_request_sends_ua_rounded_coordinates_and_no_altitude() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            content=FIXTURE.read_bytes(),
            headers={
                "Expires": "Thu, 24 Dec 2026 17:57:59 GMT",
                "Last-Modified": "Thu, 24 Dec 2026 17:26:56 GMT",
            },
        )

    got = await _client(httpx.MockTransport(handle)).fetch(37.97534, 23.73494)
    (request,) = seen
    assert request.headers["User-Agent"] == USER_AGENT
    assert dict(request.url.params) == {"lat": "37.98", "lon": "23.73"}
    assert "If-Modified-Since" not in request.headers
    assert got.forecast is not None
    assert got.expires == datetime(2026, 12, 24, 17, 57, 59, tzinfo=UTC)
    assert got.last_modified == "Thu, 24 Dec 2026 17:26:56 GMT"


async def test_altitude_is_sent_only_when_given() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=FIXTURE.read_bytes())

    await _client(httpx.MockTransport(handle)).fetch(37.98, 23.73, altitude_m=120)
    assert seen[0].url.params["altitude"] == "120"


async def test_304_with_if_modified_since_keeps_no_body() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(304, headers={"Expires": "Thu, 24 Dec 2026 21:00:00 GMT"})

    got = await _client(httpx.MockTransport(handle)).fetch(
        37.98, 23.73, if_modified_since="Thu, 24 Dec 2026 17:26:56 GMT"
    )
    assert seen[0].headers["If-Modified-Since"] == "Thu, 24 Dec 2026 17:26:56 GMT"
    assert got.forecast is None
    assert got.expires == datetime(2026, 12, 24, 21, tzinfo=UTC)


@pytest.mark.parametrize("status", [403, 429, 500, 503])
async def test_error_statuses_are_unavailable(status: int) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(status))
    with pytest.raises(WeatherUnavailable):
        await _client(transport).fetch(37.98, 23.73)


async def test_timeout_is_unavailable() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(WeatherUnavailable):
        await _client(httpx.MockTransport(handle)).fetch(37.98, 23.73)


async def test_a_body_that_is_not_compact_is_unavailable() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"type": "Feature"}))
    with pytest.raises(WeatherUnavailable):
        await _client(transport).fetch(37.98, 23.73)


def test_contract_stored_compact_response() -> None:
    """A real answer of 2026-12-24 (plan §6, point 27): the names we read are there."""
    forecast = parse_compact(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert forecast.updated_at == datetime(2026, 12, 24, 17, 14, 58, tzinfo=UTC)
    assert len(forecast.steps) == 89
    first = forecast.steps[0]
    assert first.time == datetime(2026, 12, 24, 17, tzinfo=UTC)
    assert first.temp_c == 11.5
    assert forecast.steps[-1].time == datetime(2027, 1, 3, tzinfo=UTC)
    times = [s.time for s in forecast.steps]
    assert times == sorted(times)
