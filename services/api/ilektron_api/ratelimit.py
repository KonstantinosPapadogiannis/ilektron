"""Per-client rate limits in Redis (ADR 0015).

A fixed window per policy and client: ``INCR rl:{policy}:{client}:{window}``, the key's
TTL set on its first increment. The window comes from ``Now``, so tests pin it. The
client is the address uvicorn reports, the real one only because uvicorn trusts Caddy's
X-Forwarded-For (compose: ``--proxy-headers --forwarded-allow-ips``); without that, all
visitors would count as one, Caddy. It is grouped (IPv6 by /64) and then HMAC'd, so
neither Redis nor its snapshots on disk ever hold an address.

Limits fail open: while Redis is down or slow, requests are served without them.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import math
import secrets
from dataclasses import dataclass
from datetime import datetime

from fastapi import Request
from redis.exceptions import RedisError

from ilektron_api.clock import Now
from ilektron_common.problem import ProblemError
from ilektron_common.settings import Settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Policy:
    name: str
    limit: int
    window_s: int


# Requests per client per window. READ covers every public GET; COMPUTE the cost
# estimate, which the planner calls again on every change of its inputs.
READ = Policy("read", limit=300, window_s=60)
COMPUTE = Policy("compute", limit=120, window_s=60)
# Enquiries per client per hour: a person sends one, perhaps a correction; more is a
# script (ADR 0016).
ENQUIRY = Policy("enquiry", limit=5, window_s=3600)


def client_bucket(host: str) -> str:
    """What counts as one client: an IPv4 address, or an IPv6 /64 -- a subscriber's usual
    allocation, so rotating privacy addresses inside it share one count."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return str(ip.ipv4_mapped)
        return str(ipaddress.IPv6Network((ip, 64), strict=False))
    return str(ip)


def client_id(host: str, key: bytes) -> str:
    return hmac.new(key, client_bucket(host).encode(), hashlib.sha256).hexdigest()[:32]


def hmac_key(settings: Settings) -> bytes:
    if settings.ratelimit_key and settings.ratelimit_key.get_secret_value():
        return settings.ratelimit_key.get_secret_value().encode()
    return secrets.token_bytes(32)


def window(now: datetime, window_s: int) -> tuple[int, int]:
    """The fixed window ``now`` falls in, and the whole seconds left in it (at least 1)."""
    ts = now.timestamp()
    index = int(ts // window_s)
    return index, max(1, math.ceil((index + 1) * window_s - ts))


class RateLimit:
    """Router dependency: counts the request against ``policy`` and refuses it with 429
    once its client is over the limit for the current window."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy

    async def __call__(self, request: Request, now: Now) -> None:
        index, seconds_left = window(now, self.policy.window_s)
        client = client_id(
            request.client.host if request.client else "", request.app.state.ratelimit_key
        )
        key = f"rl:{self.policy.name}:{client}:{index}"
        try:
            async with request.app.state.redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, self.policy.window_s, nx=True)
                count, _ = await pipe.execute()
        except RedisError as exc:
            # An outage of the counters must not take the public API down with it.
            log.warning(
                "rate limit not applied",
                extra={"policy": self.policy.name, "error": type(exc).__name__},
            )
            return
        if count > self.policy.limit:
            raise ProblemError(
                429,
                "rate_limited",
                "Too Many Requests",
                detail=f"Over {self.policy.limit} requests in {self.policy.window_s} s.",
                headers={"Retry-After": str(seconds_left)},
            )
