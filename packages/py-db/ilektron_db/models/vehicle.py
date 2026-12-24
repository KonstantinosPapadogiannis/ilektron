"""The vehicle catalogue (plan §2.3, ``vehicles``; Φ4-T1, ADR 0022).

Rows come from Open EV Data at a pinned commit and from ``config/vehicles_extra.yaml``,
both written by the worker's ``vehicles_import``. A row's id is the source's UUID, so the
web's fleet keeps its ids. ``config/vehicles_corrections.yaml`` corrects source rows from
the makers' documents and leaves out second copies of a car (ADR 0023);
``dc_curve_is_default`` marks a curve that is an estimate. ``source_url`` is the pinned
file for Open EV Data and the official brochure for a row of the extra file.

The plan's ``ports`` is two arrays, AC and DC, in the source's own vocabulary (``type2``,
``ccs``, ``chademo``, ...); M2 maps them to the registry's connector standards. A value
the source gives but the import does not trust (an on-board charger above 22 kW, which
is the battery size copied into the field) is NULL, not a guess.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Double,
    SmallInteger,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base

SOURCES = ("open-ev-data", "extra")

# One folded key per vehicle: search_fold (0004), then words of letters and digits, each
# after one space (" volkswagen id 3 pro s"). The API folds the query the same way and
# matches each of its words from the start of a word, letting it run on across the
# spaces, so «ID.3», «id 3» and «id3» meet but «id3» does not find «BYD 3» (" bid 3").
# The maker's spelling of the make follows the catalogue's when they differ (0007):
# " mercedes mercedes benz eqa 250", so «Mercedes-Benz EQA» is found as the web writes it.
SEARCH_KEY = (
    "' ' || btrim(regexp_replace(search_fold("
    "brand || coalesce(' ' || nullif(vehicle_brand_name(brand), brand), '')"
    " || ' ' || model || ' ' || coalesce(variant, '')), '[^a-z0-9]+', ' ', 'g'))"
)


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint(f"source IN {SOURCES}", name="source_known"),
        CheckConstraint("usable_kwh > 0 AND usable_kwh <= 250", name="usable_kwh_range"),
        CheckConstraint(
            "consumption_kwh_100km >= 10 AND consumption_kwh_100km <= 40",
            name="consumption_range",
        ),
        CheckConstraint("obc_kw > 0 AND obc_kw <= 22", name="obc_kw_range"),
        CheckConstraint("ac_phases IN (1, 2, 3)", name="ac_phases_known"),
        CheckConstraint("dc_max_kw > 0", name="dc_max_kw_positive"),
        CheckConstraint("jsonb_typeof(dc_curve) = 'array'", name="dc_curve_array"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    brand: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    variant: Mapped[str | None] = mapped_column(Text)
    release_year: Mapped[int | None] = mapped_column(SmallInteger)
    usable_kwh: Mapped[float] = mapped_column(Double)
    consumption_kwh_100km: Mapped[float] = mapped_column(Double)
    obc_kw: Mapped[float | None] = mapped_column(Double)
    ac_phases: Mapped[int | None] = mapped_column(SmallInteger)
    ac_ports: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    dc_max_kw: Mapped[float | None] = mapped_column(Double)
    dc_ports: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    # [{"soc": 0..100, "kw": ...}], sorted by soc; NULL when the source has no curve.
    dc_curve: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    dc_curve_is_default: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    source: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    search_key: Mapped[str] = mapped_column(Text, Computed(SEARCH_KEY, persisted=True))
