"""Collection runs, status history and operator liveness (plan §2.3).

``status_events`` is partitioned by month on ``observed_at``. The migration creates the
partitions for the month it runs in and the next one; creating the later ones and
dropping old ones (retention, decision 12) is the worker's job (Φ1-T4).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base
from ilektron_db.models.network import Timestamp

SYNC_FEEDS = ("static", "dynamic")
# ok: swapped in · not_modified: 304, nothing written · rejected: the file was read but
# failed a check (count drop), nothing written · failed: fetch, parse or swap error.
SYNC_OUTCOMES = ("ok", "not_modified", "rejected", "failed")


class SyncRun(Base):
    """One row per attempt, successful or not; the freshness KPI is read from here."""

    __tablename__ = "sync_runs"
    __table_args__ = (
        CheckConstraint(f"feed IN {SYNC_FEEDS}", name="feed_known"),
        CheckConstraint(f"outcome IN {SYNC_OUTCOMES}", name="outcome_known"),
        Index("ix_sync_runs_feed_started_at", "feed", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    feed: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(Timestamp)
    finished_at: Mapped[datetime] = mapped_column(Timestamp)
    outcome: Mapped[str] = mapped_column(Text)
    http_status: Mapped[int | None]
    etag: Mapped[str | None] = mapped_column(Text)
    last_modified: Mapped[datetime | None] = mapped_column(Timestamp)
    bytes: Mapped[int | None] = mapped_column(BigInteger)
    counts: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    duration_ms: Mapped[int] = mapped_column(Integer)
    # Exception type and a short message only; never input values or secrets.
    error: Mapped[str | None] = mapped_column(Text)


class StatusEvent(Base):
    """A status transition of one EVSE, written only when the status changes (Φ1-T4)."""

    __tablename__ = "status_events"
    __table_args__ = ({"postgresql_partition_by": "RANGE (observed_at)"},)

    evse_id: Mapped[int] = mapped_column(ForeignKey("evses.id"), primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(Timestamp, primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    previous_status: Mapped[str | None] = mapped_column(Text)
    source_last_updated: Mapped[datetime] = mapped_column(Timestamp)
    sync_run_id: Mapped[int] = mapped_column(ForeignKey("sync_runs.id"))


class OperatorHeartbeat(Base):
    """The last time any EVSE of an operator changed status (stale rule, decision N1)."""

    __tablename__ = "operator_heartbeats"

    operator_id: Mapped[int] = mapped_column(ForeignKey("operators.id"), primary_key=True)
    last_change_at: Mapped[datetime | None] = mapped_column(Timestamp)
    checked_at: Mapped[datetime] = mapped_column(Timestamp)
