"""Responses computed once and served from Redis for a short while (ADR 0015).

An entry carries the time it was computed, and whether it is still fresh is judged from
that time on the ``Now`` clock, not by Redis's TTL, which only clears old entries out.
So tests pin it through ``get_now``, and an entry from a clock ahead of this one, whose
age cannot be known, is recomputed instead of served. An entry that no longer parses,
e.g. one written by an older release, is a miss as well, and so is a Redis that is down:
the response is then computed for every request until Redis is back.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from pydantic import AwareDatetime, BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

log = logging.getLogger(__name__)


class _Entry[M: BaseModel](BaseModel):
    computed_at: AwareDatetime
    body: M


class ResponseCache[M: BaseModel]:
    def __init__(self, key: str, model: type[M], ttl: timedelta) -> None:
        self.key = key
        self.ttl = ttl
        self._entry = _Entry[model]  # type: ignore[valid-type]

    async def get(self, redis: Redis, now: datetime) -> tuple[M, int] | None:
        """The cached body and its age in whole seconds, if an entry is fresh at ``now``."""
        try:
            raw = await redis.get(self.key)
        except RedisError as exc:
            log.warning("cache not read", extra={"key": self.key, "error": type(exc).__name__})
            return None
        if raw is None:
            return None
        try:
            entry = self._entry.model_validate_json(raw)
        except ValidationError:
            return None
        age = now - entry.computed_at
        if not timedelta(0) <= age < self.ttl:
            return None
        return entry.body, int(age.total_seconds())

    async def put(self, redis: Redis, body: M, now: datetime) -> None:
        entry = self._entry(computed_at=now, body=body)
        try:
            await redis.set(self.key, entry.model_dump_json(), ex=int(self.ttl.total_seconds()))
        except RedisError as exc:
            log.warning("cache not written", extra={"key": self.key, "error": type(exc).__name__})
