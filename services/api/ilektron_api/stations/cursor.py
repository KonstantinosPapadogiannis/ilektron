"""Opaque keyset cursor for ``GET /api/v1/stations`` (ADR 0012).

Encodes the ``(last_updated, id)`` pair the list query orders and filters on, so a
cursor is exact even when many locations share one ``last_updated``.
"""

from __future__ import annotations

import base64
from datetime import datetime

_SEP = "\x00"


class InvalidCursor(ValueError):
    pass


def encode_cursor(last_updated: datetime, location_id: str) -> str:
    raw = f"{last_updated.isoformat()}{_SEP}{location_id}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(token: str) -> tuple[datetime, str]:
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        iso, location_id = raw.split(_SEP)
        return datetime.fromisoformat(iso), location_id
    except Exception as exc:
        raise InvalidCursor(f"invalid cursor: {token!r}") from exc
