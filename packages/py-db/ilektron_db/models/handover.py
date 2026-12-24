"""Handover points (plan §2.3 gap 11, ``handover_points``; Φ4-T2, ADR 0025).

Rows come from ``config/handover_points.yaml``, written by the worker's
``handover_points``. Each coordinate is an OpenStreetMap element, and ``source`` is its
URL; ``position`` is the order the board lists the points in.
"""

from __future__ import annotations

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import CheckConstraint, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base

KINDS = ("airport", "port", "rail", "city")


class HandoverPoint(Base):
    __tablename__ = "handover_points"
    __table_args__ = (
        CheckConstraint(f"kind IN {KINDS}", name="kind_known"),
        CheckConstraint("source LIKE 'https://%'", name="source_https"),
    )

    slug: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger)
    name_el: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    geom: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))
    source: Mapped[str] = mapped_column(Text)
