"""MET Norway Locationforecast 2.0, ``compact`` (plan §1.6, ADR 0029).

The terms: a User-Agent that names the app and a way to reach it (else 403), at most 4
decimals in a coordinate (we send 2, about 1 km, so that nearby charges share a request
and the driver's position is not sent more precisely than the forecast needs),
``Expires`` and ``If-Modified-Since`` respected. Any answer but 200 or 304, a timeout or
a body that is not ``compact`` is ``WeatherUnavailable``: the plan then goes on without
the weather. Nothing is logged with the URL, which carries a position.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from email.utils import parsedate_to_datetime
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Protocol

import httpx

from ilektron_api.domain.weather.advice import Forecast, Step


def _version() -> str:
    try:
        return version("ilektron-api")
    except PackageNotFoundError:
        return "0.1.0"


USER_AGENT = f"ilektron/{_version()} https://github.com/KonstantinosPapadogiannis/ilektron"


class WeatherUnavailable(Exception):
    """MET gave no forecast: an error status, a timeout, or a body we cannot read."""


def round_coord(value: float) -> float:
    """Two decimals, halves away from zero (``round`` would round 37.975 down)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Fetched:
    """A 200 (``forecast`` set) or a 304 (``forecast`` None), with the headers kept."""

    forecast: Forecast | None
    expires: datetime | None
    last_modified: str | None


class Met(Protocol):
    async def fetch(
        self,
        lat: float,
        lon: float,
        *,
        altitude_m: int | None = None,
        if_modified_since: str | None = None,
    ) -> Fetched: ...


def _time(value: object) -> datetime:
    if not isinstance(value, str):
        raise WeatherUnavailable("a time is not a string")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise WeatherUnavailable("a time has no zone")
    return parsed.astimezone(UTC)


def parse_compact(body: object) -> Forecast:
    """``properties.meta.updated_at`` and each step's ``instant.details.air_temperature``."""
    try:
        props: Mapping[str, Any] = body["properties"]  # type: ignore[index]
        updated_at = _time(props["meta"]["updated_at"])
        steps = []
        for item in props["timeseries"]:
            temp = item["data"]["instant"]["details"].get("air_temperature")
            if isinstance(temp, bool) or not isinstance(temp, int | float):
                continue
            steps.append(Step(_time(item["time"]), float(temp)))
    except (KeyError, TypeError, ValueError) as exc:
        raise WeatherUnavailable("not a compact forecast") from exc
    if not steps:
        raise WeatherUnavailable("no temperatures")
    steps.sort(key=lambda s: s.time)
    return Forecast(updated_at=updated_at, steps=tuple(steps))


def _http_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).astimezone(UTC)
    except (TypeError, ValueError):
        return None


class MetClient:
    def __init__(self, client: httpx.AsyncClient, endpoint: str, *, timeout_s: float) -> None:
        self._client = client
        self._endpoint = endpoint
        self._timeout = timeout_s

    async def fetch(
        self,
        lat: float,
        lon: float,
        *,
        altitude_m: int | None = None,
        if_modified_since: str | None = None,
    ) -> Fetched:
        params = {"lat": f"{round_coord(lat):.2f}", "lon": f"{round_coord(lon):.2f}"}
        if altitude_m is not None:
            params["altitude"] = str(altitude_m)
        headers = {"User-Agent": USER_AGENT}
        if if_modified_since:
            headers["If-Modified-Since"] = if_modified_since
        try:
            response = await self._client.get(
                self._endpoint, params=params, headers=headers, timeout=self._timeout
            )
        except httpx.HTTPError as exc:
            raise WeatherUnavailable(type(exc).__name__) from None
        expires = _http_date(response.headers.get("Expires"))
        last_modified = response.headers.get("Last-Modified") or if_modified_since
        if response.status_code == 304:
            return Fetched(None, expires, last_modified)
        if response.status_code != 200:
            raise WeatherUnavailable(f"status {response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise WeatherUnavailable("not JSON") from exc
        return Fetched(parse_compact(body), expires, last_modified)
