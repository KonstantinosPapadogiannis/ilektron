"""Data quality issues found by the M13 rules (Φ1-T6)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, Identity, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base
from ilektron_db.models.network import Timestamp

SEVERITIES = ("info", "warning", "error")

# The hand-checked doubts the worker keeps from config/position_doubts.yaml and the API
# reads (ADR 0033): the station's pin is not where it is, or its address or town is wrong.
POSITION_DOUBT = "position_doubt"
ADDRESS_DOUBT = "address_doubt"


class DataQualityIssue(Base):
    """One open or resolved issue. A rule that finds the same issue again moves
    ``last_seen_at``; at most one open row per (kind, entity)."""

    __tablename__ = "data_quality_issues"
    __table_args__ = (
        CheckConstraint(f"severity IN {SEVERITIES}", name="severity_known"),
        Index(
            "uq_data_quality_issues_open",
            "kind",
            "entity_type",
            "entity_id",
            unique=True,
            postgresql_where="resolved_at IS NULL",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(Timestamp)
