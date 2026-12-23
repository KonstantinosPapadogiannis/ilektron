"""The vehicle catalogue: Open EV Data and the extra file (plan §2.3, Φ4-T1, ADR 0022).

No foreign key points here yet; ``saved_vehicles`` (Φ6) and ``fleet_vehicles`` (Φ11)
will. The import deletes a row that leaves both sources, which is safe only until then
(ADR 0022).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEARCH_KEY = (
    "' ' || btrim(regexp_replace("
    "search_fold(brand || ' ' || model || ' ' || coalesce(variant, '')), '[^a-z0-9]+', ' ', 'g'))"
)


def upgrade() -> None:
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("brand", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("variant", sa.Text(), nullable=True),
        sa.Column("release_year", sa.SmallInteger(), nullable=True),
        sa.Column("usable_kwh", sa.Double(), nullable=False),
        sa.Column("consumption_kwh_100km", sa.Double(), nullable=False),
        sa.Column("obc_kw", sa.Double(), nullable=True),
        sa.Column("ac_phases", sa.SmallInteger(), nullable=True),
        sa.Column(
            "ac_ports",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("dc_max_kw", sa.Double(), nullable=True),
        sa.Column(
            "dc_ports",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("dc_curve", postgresql.JSONB(), nullable=True),
        sa.Column(
            "dc_curve_is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("search_key", sa.Text(), sa.Computed(SEARCH_KEY, persisted=True), nullable=False),
        sa.CheckConstraint("source IN ('open-ev-data', 'extra')", name="ck_vehicles_source_known"),
        sa.CheckConstraint(
            "usable_kwh > 0 AND usable_kwh <= 250", name="ck_vehicles_usable_kwh_range"
        ),
        sa.CheckConstraint(
            "consumption_kwh_100km >= 10 AND consumption_kwh_100km <= 40",
            name="ck_vehicles_consumption_range",
        ),
        sa.CheckConstraint("obc_kw > 0 AND obc_kw <= 22", name="ck_vehicles_obc_kw_range"),
        sa.CheckConstraint("ac_phases IN (1, 2, 3)", name="ck_vehicles_ac_phases_known"),
        sa.CheckConstraint("dc_max_kw > 0", name="ck_vehicles_dc_max_kw_positive"),
        sa.CheckConstraint("jsonb_typeof(dc_curve) = 'array'", name="ck_vehicles_dc_curve_array"),
        sa.PrimaryKeyConstraint("id", name="pk_vehicles"),
    )


def downgrade() -> None:
    op.drop_table("vehicles")
