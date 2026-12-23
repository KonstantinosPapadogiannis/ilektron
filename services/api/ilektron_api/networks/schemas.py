"""Response shapes for ``GET /api/v1/networks`` and ``/networks/{slug}`` (plan §2.4)."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from ilektron_api.stations.schemas import SocketCountOut


class NetworkOut(BaseModel):
    slug: str
    display_name: str
    station_count: int


class NetworkList(BaseModel):
    items: list[NetworkOut]


class NetworkDetailOut(BaseModel):
    """One network's page (plan §2.4). ``station_count`` counts the same locations as
    ``NetworkOut``'s, so the list and the page never disagree."""

    slug: str
    display_name: str
    station_count: int
    evse_count: int
    evses_by_effective_status: dict[str, int]
    # Stations with at least one DC connector, and the most powerful of those connectors
    # (null when the network has no DC).
    dc_station_count: int
    max_dc_kw: Decimal | None
    # Connector count per socket, shortened as in ``SummaryOut.sockets``, largest first.
    sockets: list[SocketCountOut]
    # Connectors with at least one tariff in MYFAH. Several networks publish none (plan
    # §1.1: BLINK 0/628 connectors), and the page says so instead of showing no price.
    connector_count: int
    connectors_with_tariff: int
