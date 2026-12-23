"""The contact form's time token (ADR 0016).

``GET /v1/enquiries/token`` hands the form a token that says when it was issued and is
signed with an HMAC key the browser never sees. ``POST /v1/enquiries`` takes it back
and refuses it when it is forged, younger than ``MIN_AGE`` (a script that posts the
moment it loads the page) or older than ``MAX_AGE``. Each token is good for one enquiry:
its signature is remembered in Redis until it would have expired anyway.

No third party is involved: this, the honeypot and the rate limit stand in for a captcha.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError

from ilektron_common.problem import ProblemError

log = logging.getLogger(__name__)

MIN_AGE = timedelta(seconds=3)
MAX_AGE = timedelta(hours=2)
# Keeps the token key apart from the rate-limit key it is derived from.
_LABEL = b"ilektron enquiry form token v1"


def token_key(ratelimit_key: bytes) -> bytes:
    return hmac.new(ratelimit_key, _LABEL, hashlib.sha256).digest()


def _signature(key: bytes, issued: int) -> str:
    return hmac.new(key, str(issued).encode(), hashlib.sha256).hexdigest()[:32]


def issue(key: bytes, now: datetime) -> str:
    issued = int(now.timestamp())
    return f"{issued}.{_signature(key, issued)}"


def _invalid(detail: str) -> ProblemError:
    return ProblemError(422, "form_token_invalid", "Invalid form token", detail=detail)


def issued_at(key: bytes, token: str, now: datetime) -> datetime:
    """When ``token`` was issued, if it is genuine and of the right age; else 422."""
    issued_s, _, signature = token.partition(".")
    if not issued_s.isdigit() or not hmac.compare_digest(signature, _signature(key, int(issued_s))):
        raise _invalid("The token is not one this API issued.")
    issued = datetime.fromtimestamp(int(issued_s), UTC)
    age = now - issued
    if age > MAX_AGE:
        raise _invalid("The token has expired; load the form again.")
    if age < MIN_AGE:
        wait = int((MIN_AGE - age).total_seconds()) + 1
        raise ProblemError(
            422,
            "form_too_fast",
            "Form sent too fast",
            detail=f"Send the form again in {wait} s.",
            headers={"Retry-After": str(wait)},
        )
    return issued


async def spend(redis: Redis, token: str, issued: datetime, now: datetime) -> None:
    """Marks ``token`` as used; 422 if it already was. Fails open when Redis is down,
    like the rate limits: the form keeps working, only replays go unnoticed."""
    ttl = max(1, int((issued + MAX_AGE - now).total_seconds()) + 1)
    try:
        fresh = await redis.set(f"enquiry-token:{token.partition('.')[2]}", 1, nx=True, ex=ttl)
    except RedisError as exc:
        log.warning("form token not spent", extra={"error": type(exc).__name__})
        return
    if not fresh:
        raise _invalid("The token was already used; load the form again.")
