"""The charging network as the MYFAH registry publishes it (plan §2.3).

Identity follows the source: a location is its OCPI id, an EVSE is
``(location_id, ocpi_uid)`` with an internal ``id`` that other tables reference, a
connector is ``(evse_id, ocpi_id)``. Nothing is deleted when it leaves the feed; it gets
``removed_at`` and loses it again if it comes back.

``locations.owner_name`` is kept for the brand rules (Φ1-T5) and is never exposed by
the API. Money is ``NUMERIC`` without a scale, so a price keeps every digit the source
sent and is read back as ``Decimal``.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base

Timestamp = DateTime(timezone=True)


class Operator(Base):
    """A charge point operator as named in the feed: ``(country, party_id, name)``.

    One party id can carry several names (37 party ids, 44 names on 16/12), so the
    name is part of the key; a location without an operator object has ``name_raw``
    NULL. Display names and logos come from ``brands`` (Φ1-T5), not from here.
    """

    __tablename__ = "operators"
    __table_args__ = (
        UniqueConstraint(
            "country_code",
            "party_id",
            "name_raw",
            name="uq_operators_party_name",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    country_code: Mapped[str] = mapped_column(String(2))
    party_id: Mapped[str] = mapped_column(String(3))
    name_raw: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(Text)
    logo_sha256: Mapped[str | None] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())


class Brand(Base):
    """What a driver sees (nrg, InCharge, ...). Filled from ``config/brands.yaml``."""

    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    logo_path: Mapped[str | None] = mapped_column(Text)
    logo_sha256: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str | None] = mapped_column(Text)


class Location(Base):
    __tablename__ = "locations"
    __table_args__ = (
        Index("ix_locations_geom", "geom", postgresql_using="gist"),
        Index("ix_locations_operator_id", "operator_id"),
        Index(
            "ix_locations_visible",
            "id",
            postgresql_where="publish AND NOT is_test AND removed_at IS NULL",
        ),
        Index(
            "ix_locations_search_text",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
            postgresql_where="publish AND NOT is_test AND removed_at IS NULL",
        ),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    country_code: Mapped[str] = mapped_column(String(2))
    party_id: Mapped[str] = mapped_column(String(3))
    operator_id: Mapped[int] = mapped_column(ForeignKey("operators.id"))
    suboperator_name: Mapped[str | None] = mapped_column(Text)
    # Never exposed by the API (plan §2.3); only the brand rules read it.
    owner_name: Mapped[str | None] = mapped_column(Text)
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id"))
    name: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(Text)
    postal_code: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str] = mapped_column(String(3))
    geom: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))
    parking_type: Mapped[str | None] = mapped_column(Text)
    facilities: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    directions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    time_zone: Mapped[str | None] = mapped_column(Text)
    twentyfourseven: Mapped[bool | None]
    opening_times: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    publish: Mapped[bool]
    # From config/exclusions.yaml: kept, never shown.
    is_test: Mapped[bool] = mapped_column(server_default="false")
    last_updated: Mapped[datetime] = mapped_column(Timestamp)
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(Timestamp)
    # Written by Postgres from name, address and city through search_key: search_fold
    # (migration 0004, ADR 0018) with English place names rewritten to the Greek ones
    # and kept beside them (0005, ADR 0020); never set by the collector.
    search_text: Mapped[str] = mapped_column(
        Text,
        Computed("search_key(coalesce(name, '') || ' ' || address || ' ' || city)", persisted=True),
    )


class Evse(Base):
    """One EVSE. ``status`` comes from the dynamic file; ``status_since`` is the source's
    ``last_updated`` at the last transition we saw (the stale rule is Φ1-T4)."""

    __tablename__ = "evses"
    __table_args__ = (UniqueConstraint("location_id", "ocpi_uid", name="uq_evses_location_uid"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"))
    ocpi_uid: Mapped[str] = mapped_column(Text)
    ocpi_evse_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    status_since: Mapped[datetime] = mapped_column(Timestamp)
    last_updated: Mapped[datetime] = mapped_column(Timestamp)
    status_seen_at: Mapped[datetime | None] = mapped_column(Timestamp)
    capabilities: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    parking_restrictions: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    floor_level: Mapped[str | None] = mapped_column(Text)
    physical_reference: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(Timestamp)


class Connector(Base):
    __tablename__ = "connectors"
    __table_args__ = (UniqueConstraint("evse_id", "ocpi_id", name="uq_connectors_evse_ocpi_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    evse_id: Mapped[int] = mapped_column(ForeignKey("evses.id"))
    ocpi_id: Mapped[str] = mapped_column(Text)
    standard: Mapped[str] = mapped_column(Text)
    format: Mapped[str] = mapped_column(Text)
    power_type: Mapped[str] = mapped_column(Text)
    max_voltage: Mapped[int]
    max_amperage: Mapped[int]
    # Watts as sent; missing on 55 connectors and 0 on one (17/12). kW is derived from
    # it only; the "no power" quality rule (Φ1-T6) handles the rest.
    max_electric_power: Mapped[int | None]
    kw: Mapped[Decimal | None] = mapped_column(Numeric(7, 1))
    terms_and_conditions: Mapped[str | None] = mapped_column(Text)
    last_updated: Mapped[datetime] = mapped_column(Timestamp)
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(Timestamp)


class Tariff(Base):
    """A tariff by content. The registry gives no tariff id or ``last_updated``, so the
    SHA-256 of the normalised tariff is the key (ADR 0006); only ``last_seen_at`` changes."""

    __tablename__ = "tariffs"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    currency: Mapped[str] = mapped_column(String(3))
    type: Mapped[str] = mapped_column(Text)
    # Normalised by the parser (prices and VAT as decimal strings); the Φ2 engine reads it.
    elements: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Exactly as the source sent it, for audits.
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB)
    first_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())


class TariffPriceComponent(Base):
    """The price components of a tariff as columns, so quality rules and price queries
    read ``NUMERIC`` instead of parsing JSON."""

    __tablename__ = "tariff_price_components"
    __table_args__ = (
        CheckConstraint("type IN ('ENERGY', 'FLAT', 'PARKING_TIME', 'TIME')", name="type_known"),
    )

    tariff_id: Mapped[int] = mapped_column(
        ForeignKey("tariffs.id", ondelete="CASCADE"), primary_key=True
    )
    element_index: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    component_index: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    type: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric)
    # NULL means "VAT not declared": shown as such, never assumed.
    vat: Mapped[Decimal | None] = mapped_column(Numeric)
    step_size: Mapped[int | None]


class ConnectorTariff(Base):
    """The tariffs a connector has now, in source order (DEI Blue lists two on 683)."""

    __tablename__ = "connector_tariffs"
    __table_args__ = (Index("ix_connector_tariffs_tariff_id", "tariff_id"),)

    connector_id: Mapped[int] = mapped_column(ForeignKey("connectors.id"), primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    tariff_id: Mapped[int] = mapped_column(ForeignKey("tariffs.id"))
