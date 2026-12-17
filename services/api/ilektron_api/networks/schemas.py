"""Response shapes for ``GET /api/v1/networks`` (plan §2.4)."""

from __future__ import annotations

from pydantic import BaseModel


class NetworkOut(BaseModel):
    slug: str
    display_name: str
    station_count: int


class NetworkList(BaseModel):
    items: list[NetworkOut]
