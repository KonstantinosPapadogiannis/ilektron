"""Response shapes for ``GET /api/v1/search`` (plan §2.4)."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

from ilektron_api.doubts import DOUBT_DESCRIPTION, Doubt


class SearchResultOut(BaseModel):
    id: str
    name: str | None
    address: str
    city: str
    brand: str | None
    lat: Decimal
    lon: Decimal
    doubt: Doubt | None = Field(description=DOUBT_DESCRIPTION)


class SearchResults(BaseModel):
    items: list[SearchResultOut]
