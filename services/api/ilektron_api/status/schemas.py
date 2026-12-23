"""Response shape for ``GET /api/v1/status`` (plan §2.4, ADR 0017).

Only what changes between two polls: no names, addresses, connectors or tariffs, and no
raw OCPI ``status`` either. The endpoint exists for the UI, which must read
``effective_status`` (ADR 0012), so the field it must not read is not there to read.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class EvseStatusOut(BaseModel):
    id: int
    effective_status: str
    stale: bool
    last_updated: datetime


class StationStatusOut(BaseModel):
    id: str
    evses: list[EvseStatusOut]


class StatusOut(BaseModel):
    # In the order the ids were asked, each once.
    items: list[StationStatusOut]
    # Asked ids that are not a public station (unknown, removed, unpublished, a test
    # location, or one with no EVSE left), so a client can drop them instead of
    # asking again.
    missing: list[str]
