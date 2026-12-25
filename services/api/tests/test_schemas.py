from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from ilektron_api.stations.schemas import ConnectorOut, EvseOut, StationOut


def test_station_out_never_serializes_owner_name() -> None:
    station = StationOut(
        id="GR-PPC-Scs43238-L",
        name="Σταθμός δοκιμής",
        address="Οδός 1",
        city="Αθήνα",
        country="GRC",
        lat=Decimal("37.98"),
        lon=Decimal("23.73"),
        brand=None,
        operator_name=None,
        doubt=None,
        evses=[
            EvseOut(
                id=1,
                status="AVAILABLE",
                effective_status="AVAILABLE",
                stale=False,
                last_updated=datetime(2026, 12, 17, 9, 0, tzinfo=UTC),
                connectors=[
                    ConnectorOut(
                        id=10, standard="IEC_62196_T2_COMBO", power_type="DC", kw=Decimal("150.0")
                    )
                ],
            )
        ],
    )
    dumped = station.model_dump()
    assert "owner_name" not in dumped
    assert dumped["evses"][0]["connectors"][0]["kw"] == Decimal("150.0")
