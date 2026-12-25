"""The N1 stale rule's one consumer on the read path (ADR 0012).

An EVSE's raw OCPI ``status`` is never shown as-is: it is masked to ``UNKNOWN``
whenever ``is_stale()`` says its operator has gone quiet (by day, or since before 21:00
at night, ADR 0031).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from ilektron_common.staleness import is_stale


class EffectiveStatus(BaseModel):
    status: str
    stale: bool


def effective_status(
    raw_status: str, operator_last_change_at: datetime | None, now: datetime
) -> EffectiveStatus:
    if is_stale(operator_last_change_at, now):
        return EffectiveStatus(status="UNKNOWN", stale=True)
    return EffectiveStatus(status=raw_status, stale=False)
