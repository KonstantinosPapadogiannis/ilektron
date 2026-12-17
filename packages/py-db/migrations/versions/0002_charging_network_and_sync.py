"""Charging network, sync runs, status history and data quality (plan §2.3).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-17

``status_events`` is partitioned by month; this revision creates the partitions for the
month it runs in and the next one. Later months are created by the worker (Φ1-T4).
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")


def _ts(name: str, *, nullable: bool = False, now: bool = False) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=NOW if now else None,
        nullable=nullable,
    )


def _month_start(day: date, add: int = 0) -> date:
    months = day.year * 12 + day.month - 1 + add
    return date(months // 12, months % 12 + 1, 1)


def upgrade() -> None:
    op.create_table(
        "operators",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("party_id", sa.String(3), nullable=False),
        sa.Column("name_raw", sa.Text(), nullable=True),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("logo_url", sa.Text(), nullable=True),
        sa.Column("logo_sha256", sa.String(64), nullable=True),
        _ts("first_seen_at", now=True),
        _ts("last_seen_at", now=True),
        sa.PrimaryKeyConstraint("id", name="pk_operators"),
        sa.UniqueConstraint(
            "country_code",
            "party_id",
            "name_raw",
            name="uq_operators_party_name",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "brands",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("logo_path", sa.Text(), nullable=True),
        sa.Column("logo_sha256", sa.String(64), nullable=True),
        sa.Column("source", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_brands"),
        sa.UniqueConstraint("slug", name="uq_brands_slug"),
    )
    op.create_table(
        "locations",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("party_id", sa.String(3), nullable=False),
        sa.Column("operator_id", sa.BigInteger(), nullable=False),
        sa.Column("suboperator_name", sa.Text(), nullable=True),
        sa.Column("owner_name", sa.Text(), nullable=True),
        sa.Column("brand_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.Text(), nullable=False),
        sa.Column("postal_code", sa.Text(), nullable=True),
        sa.Column("country", sa.String(3), nullable=False),
        sa.Column(
            "geom",
            Geography(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("parking_type", sa.Text(), nullable=True),
        sa.Column("facilities", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("directions", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("time_zone", sa.Text(), nullable=True),
        sa.Column("twentyfourseven", sa.Boolean(), nullable=True),
        sa.Column("opening_times", postgresql.JSONB(), nullable=True),
        sa.Column("publish", sa.Boolean(), nullable=False),
        sa.Column("is_test", sa.Boolean(), server_default="false", nullable=False),
        _ts("last_updated"),
        _ts("first_seen_at", now=True),
        _ts("last_seen_at", now=True),
        _ts("removed_at", nullable=True),
        sa.ForeignKeyConstraint(
            ["operator_id"], ["operators.id"], name="fk_locations_operator_id_operators"
        ),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], name="fk_locations_brand_id_brands"),
        sa.PrimaryKeyConstraint("id", name="pk_locations"),
    )
    op.create_index("ix_locations_geom", "locations", ["geom"], postgresql_using="gist")
    op.create_index("ix_locations_operator_id", "locations", ["operator_id"])
    op.create_index(
        "ix_locations_visible",
        "locations",
        ["id"],
        postgresql_where="publish AND NOT is_test AND removed_at IS NULL",
    )
    op.create_table(
        "evses",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("location_id", sa.Text(), nullable=False),
        sa.Column("ocpi_uid", sa.Text(), nullable=False),
        sa.Column("ocpi_evse_id", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        _ts("status_since"),
        _ts("last_updated"),
        _ts("status_seen_at", nullable=True),
        sa.Column("capabilities", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column(
            "parking_restrictions", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("floor_level", sa.Text(), nullable=True),
        sa.Column("physical_reference", sa.Text(), nullable=True),
        _ts("first_seen_at", now=True),
        _ts("removed_at", nullable=True),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name="fk_evses_location_id_locations"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evses"),
        sa.UniqueConstraint("location_id", "ocpi_uid", name="uq_evses_location_uid"),
    )
    op.create_table(
        "connectors",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("evse_id", sa.BigInteger(), nullable=False),
        sa.Column("ocpi_id", sa.Text(), nullable=False),
        sa.Column("standard", sa.Text(), nullable=False),
        sa.Column("format", sa.Text(), nullable=False),
        sa.Column("power_type", sa.Text(), nullable=False),
        sa.Column("max_voltage", sa.Integer(), nullable=False),
        sa.Column("max_amperage", sa.Integer(), nullable=False),
        sa.Column("max_electric_power", sa.Integer(), nullable=True),
        sa.Column("kw", sa.Numeric(7, 1), nullable=True),
        sa.Column("terms_and_conditions", sa.Text(), nullable=True),
        _ts("last_updated"),
        _ts("first_seen_at", now=True),
        _ts("removed_at", nullable=True),
        sa.ForeignKeyConstraint(["evse_id"], ["evses.id"], name="fk_connectors_evse_id_evses"),
        sa.PrimaryKeyConstraint("id", name="pk_connectors"),
        sa.UniqueConstraint("evse_id", "ocpi_id", name="uq_connectors_evse_ocpi_id"),
    )
    op.create_table(
        "tariffs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("elements", postgresql.JSONB(), nullable=False),
        sa.Column("raw", postgresql.JSONB(), nullable=False),
        _ts("first_seen_at", now=True),
        _ts("last_seen_at", now=True),
        sa.PrimaryKeyConstraint("id", name="pk_tariffs"),
        sa.UniqueConstraint("content_hash", name="uq_tariffs_content_hash"),
    )
    op.create_table(
        "tariff_price_components",
        sa.Column("tariff_id", sa.BigInteger(), nullable=False),
        sa.Column("element_index", sa.SmallInteger(), nullable=False),
        sa.Column("component_index", sa.SmallInteger(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("price", sa.Numeric(), nullable=False),
        sa.Column("vat", sa.Numeric(), nullable=True),
        sa.Column("step_size", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "type IN ('ENERGY', 'FLAT', 'PARKING_TIME', 'TIME')",
            name="ck_tariff_price_components_type_known",
        ),
        sa.ForeignKeyConstraint(
            ["tariff_id"],
            ["tariffs.id"],
            name="fk_tariff_price_components_tariff_id_tariffs",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "tariff_id", "element_index", "component_index", name="pk_tariff_price_components"
        ),
    )
    op.create_table(
        "connector_tariffs",
        sa.Column("connector_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("tariff_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["connector_id"], ["connectors.id"], name="fk_connector_tariffs_connector_id_connectors"
        ),
        sa.ForeignKeyConstraint(
            ["tariff_id"], ["tariffs.id"], name="fk_connector_tariffs_tariff_id_tariffs"
        ),
        sa.PrimaryKeyConstraint("connector_id", "position", name="pk_connector_tariffs"),
    )
    op.create_index("ix_connector_tariffs_tariff_id", "connector_tariffs", ["tariff_id"])

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("feed", sa.Text(), nullable=False),
        _ts("started_at"),
        _ts("finished_at"),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("etag", sa.Text(), nullable=True),
        _ts("last_modified", nullable=True),
        sa.Column("bytes", sa.BigInteger(), nullable=True),
        sa.Column("counts", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint("feed IN ('static', 'dynamic')", name="ck_sync_runs_feed_known"),
        sa.CheckConstraint(
            "outcome IN ('ok', 'not_modified', 'rejected', 'failed')",
            name="ck_sync_runs_outcome_known",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sync_runs"),
    )
    op.create_index("ix_sync_runs_feed_started_at", "sync_runs", ["feed", "started_at"])
    op.create_table(
        "status_events",
        sa.Column("evse_id", sa.BigInteger(), nullable=False),
        _ts("observed_at"),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("previous_status", sa.Text(), nullable=True),
        _ts("source_last_updated"),
        sa.Column("sync_run_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["evse_id"], ["evses.id"], name="fk_status_events_evse_id_evses"),
        sa.ForeignKeyConstraint(
            ["sync_run_id"], ["sync_runs.id"], name="fk_status_events_sync_run_id_sync_runs"
        ),
        sa.PrimaryKeyConstraint("evse_id", "observed_at", name="pk_status_events"),
        postgresql_partition_by="RANGE (observed_at)",
    )
    this_month = _month_start(datetime.now(UTC).date())
    for add in (0, 1):
        start, end = _month_start(this_month, add), _month_start(this_month, add + 1)
        op.execute(
            f"CREATE TABLE status_events_{start:%Y_%m} PARTITION OF status_events "
            f"FOR VALUES FROM ('{start.isoformat()} 00:00+00') TO ('{end.isoformat()} 00:00+00')"
        )
    op.create_table(
        "operator_heartbeats",
        sa.Column("operator_id", sa.BigInteger(), nullable=False),
        _ts("last_change_at", nullable=True),
        _ts("checked_at"),
        sa.ForeignKeyConstraint(
            ["operator_id"], ["operators.id"], name="fk_operator_heartbeats_operator_id_operators"
        ),
        sa.PrimaryKeyConstraint("operator_id", name="pk_operator_heartbeats"),
    )
    op.create_table(
        "data_quality_issues",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("details", postgresql.JSONB(), server_default="{}", nullable=False),
        _ts("first_seen_at", now=True),
        _ts("last_seen_at", now=True),
        _ts("resolved_at", nullable=True),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'error')", name="ck_data_quality_issues_severity_known"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_data_quality_issues"),
    )
    op.create_index(
        "uq_data_quality_issues_open",
        "data_quality_issues",
        ["kind", "entity_type", "entity_id"],
        unique=True,
        postgresql_where="resolved_at IS NULL",
    )


def downgrade() -> None:
    # Dropping the partitioned parent drops every partition with it.
    for table in (
        "data_quality_issues",
        "operator_heartbeats",
        "status_events",
        "sync_runs",
        "connector_tariffs",
        "tariff_price_components",
        "tariffs",
        "connectors",
        "evses",
        "locations",
        "brands",
        "operators",
    ):
        op.drop_table(table)
