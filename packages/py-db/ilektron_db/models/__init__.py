"""Every mapped table, imported here so ``Base.metadata`` is complete for Alembic."""

from ilektron_db.base import Base
from ilektron_db.models.contact import ContactMessage
from ilektron_db.models.handover import HandoverPoint
from ilektron_db.models.network import (
    Brand,
    Connector,
    ConnectorTariff,
    Evse,
    Location,
    Operator,
    Tariff,
    TariffPriceComponent,
)
from ilektron_db.models.quality import DataQualityIssue
from ilektron_db.models.sync import OperatorHeartbeat, StatusEvent, SyncRun
from ilektron_db.models.vehicle import Vehicle

__all__ = [
    "Base",
    "Brand",
    "Connector",
    "ConnectorTariff",
    "ContactMessage",
    "DataQualityIssue",
    "Evse",
    "HandoverPoint",
    "Location",
    "Operator",
    "OperatorHeartbeat",
    "StatusEvent",
    "SyncRun",
    "Tariff",
    "TariffPriceComponent",
    "Vehicle",
]
