"""Handover points: where a car is handed over (plan §2.3 gap 11, Φ4-T2, ADR 0025).

The worker writes the rows from ``config/handover_points.yaml``; each coordinate is an
OpenStreetMap element, and ``source`` is its URL. ``position`` is the point's place in
the file, which is the order the board lists them in. The table holds ten rows and is
only ever the outer side of a spatial join on ``locations``, so its ``geom`` has no index.
``altitude_m`` comes with the weather (Φ4β).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "handover_points",
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("name_el", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column(
            "geom",
            Geography(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("source", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('airport', 'port', 'rail', 'city')", name="ck_handover_points_kind_known"
        ),
        sa.CheckConstraint("source LIKE 'https://%'", name="ck_handover_points_source_https"),
        sa.PrimaryKeyConstraint("slug", name="pk_handover_points"),
    )


def downgrade() -> None:
    op.drop_table("handover_points")
