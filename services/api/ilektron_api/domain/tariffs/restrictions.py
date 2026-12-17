"""OCPI 2.2.1 ``TariffRestrictions``: whether an element applies at a given instant.

Only the time-of-day restriction is evaluated against a point in time today
(``start_time``/``end_time``); the other OCPI restriction fields (date range,
day of week, kWh/power/current/duration min-max) are accepted but a session that
needs them splits on time-of-day alone for M1 -- the golden set has no case that
needs them, and features.md lists only the time restriction as something a real
tariff in the registry uses (ToU).
"""

from __future__ import annotations

from datetime import time
from typing import Any

from pydantic import BaseModel, Field


class Restrictions(BaseModel):
    start_time: str | None = None
    end_time: str | None = None

    @classmethod
    def from_raw(cls, raw: dict[str, Any] | None) -> Restrictions:
        if not raw:
            return cls()
        return cls(start_time=raw.get("start_time"), end_time=raw.get("end_time"))

    def applies_at(self, local_time: time) -> bool:
        """``start_time`` is inclusive, ``end_time`` exclusive; ``00:00`` as the end
        means midnight (end of day), never a zero-length window."""
        if self.start_time is None and self.end_time is None:
            return True
        start = _parse(self.start_time) if self.start_time else time.min
        end = _parse(self.end_time) if self.end_time else None
        if end is None or end == time.min:
            # No end, or "00:00": the window runs to (and including) midnight.
            return local_time >= start
        if start <= end:
            return start <= local_time < end
        # Wraps past midnight, e.g. 23:00-07:00.
        return local_time >= start or local_time < end


def _parse(value: str) -> time:
    hh, mm = value.split(":")
    return time(int(hh), int(mm))


class TariffElementRule(BaseModel):
    price_components: list[dict[str, Any]]
    restrictions: Restrictions = Field(default_factory=Restrictions)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> TariffElementRule:
        return cls(
            price_components=raw["price_components"],
            restrictions=Restrictions.from_raw(raw.get("restrictions")),
        )
