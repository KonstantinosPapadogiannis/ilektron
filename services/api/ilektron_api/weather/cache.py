"""When MET is asked again, and what is served meanwhile (ADR 0029).

One entry per rounded position (``weather:met:{lat}:{lon}``) holds the forecast, the
``Last-Modified`` to send back and two times: ``expires`` (MET's header) and
``checked_at`` (our last 200 or 304). A lock key (``weather:met:lock:…``, SET NX, 3 hours)
is set before every request, failed ones too, so the same request never goes out twice
within 3 hours (plan §1.6), whichever API process asks.

- Before ``expires``: the entry, no request.
- After it, with the lock free: a request, with ``If-Modified-Since``; a 304 renews the
  entry, a 200 replaces it.
- After it, with the lock held: the entry, but only while it is less than 3 hours from
  ``checked_at``: within that it is the newest forecast the terms let us have.
- A failed request, a missing entry, or Redis down: no forecast. An entry that MET has
  not confirmed in the last 3 hours is never served as current. With Redis down no
  request is made either, since the 3-hour rule could not be kept.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Protocol

from pydantic import AwareDatetime, BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from ilektron_api.domain.weather.advice import Forecast, Step
from ilektron_api.weather.client import Met, WeatherUnavailable, round_coord

log = logging.getLogger(__name__)

# The entry outlives the forecast's 9 days, so that If-Modified-Since can still be sent.
ENTRY_TTL = timedelta(days=10)


class Store(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ex: int) -> None: ...
    async def set_nx(self, key: str, value: str, ex: int) -> bool: ...


class RedisStore:
    """``Store`` on redis.asyncio (``decode_responses=True``)."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get(self, key: str) -> str | None:
        value = await self._redis.get(key)
        return value if isinstance(value, str) else None

    async def set(self, key: str, value: str, ex: int) -> None:
        await self._redis.set(key, value, ex=ex)

    async def set_nx(self, key: str, value: str, ex: int) -> bool:
        return bool(await self._redis.set(key, value, ex=ex, nx=True))


class _Step(BaseModel):
    time: AwareDatetime
    temp_c: float


class _Entry(BaseModel):
    updated_at: AwareDatetime
    steps: list[_Step]
    expires: AwareDatetime | None
    last_modified: str | None
    checked_at: AwareDatetime

    def forecast(self) -> Forecast:
        return Forecast(
            updated_at=self.updated_at,
            steps=tuple(Step(s.time, s.temp_c) for s in self.steps),
        )


def _entry(forecast: Forecast, expires: datetime | None, lm: str | None, now: datetime) -> _Entry:
    return _Entry(
        updated_at=forecast.updated_at,
        steps=[_Step(time=s.time, temp_c=s.temp_c) for s in forecast.steps],
        expires=expires,
        last_modified=lm,
        checked_at=now,
    )


class WeatherCache:
    def __init__(self, store: Store, met: Met, *, min_interval: timedelta) -> None:
        self._store = store
        self._met = met
        self._interval = min_interval

    async def forecast(self, lat: float, lon: float, now: datetime) -> Forecast | None:
        place = f"{round_coord(lat):.2f}:{round_coord(lon):.2f}"
        key, lock = f"weather:met:{place}", f"weather:met:lock:{place}"
        try:
            entry = await self._read(key)
            if entry is not None and entry.expires is not None and now < entry.expires:
                return entry.forecast()
            if not await self._store.set_nx(
                lock, now.isoformat(), int(self._interval.total_seconds())
            ):
                if entry is not None and now - entry.checked_at < self._interval:
                    return entry.forecast()
                return None
        except (RedisError, OSError) as exc:  # Redis down or slow: ask MET nothing
            log.warning("weather cache unavailable", extra={"error": type(exc).__name__})
            return None
        try:
            got = await self._met.fetch(
                lat, lon, if_modified_since=entry.last_modified if entry else None
            )
        except WeatherUnavailable as exc:
            log.warning("weather unavailable", extra={"error": str(exc)})
            return None
        if got.forecast is not None:
            fresh = _entry(got.forecast, got.expires, got.last_modified, now)
        elif entry is not None:  # 304
            fresh = entry.model_copy(
                update={
                    "expires": got.expires,
                    "checked_at": now,
                    "last_modified": got.last_modified or entry.last_modified,
                }
            )
        else:  # a 304 to a request without If-Modified-Since: nothing to renew
            return None
        try:
            await self._store.set(key, fresh.model_dump_json(), int(ENTRY_TTL.total_seconds()))
        except (RedisError, OSError) as exc:
            log.warning("weather not cached", extra={"error": type(exc).__name__})
        return fresh.forecast()

    async def _read(self, key: str) -> _Entry | None:
        raw = await self._store.get(key)
        if raw is None:
            return None
        try:
            return _Entry.model_validate_json(raw)
        except ValidationError:
            return None
