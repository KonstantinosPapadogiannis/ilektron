"""Vehicle search: the makers' own spellings of a make (Φ4, Task C; ADR 0022, 0024).

The catalogue writes some makes otherwise than their makers do: «Mercedes» for
Mercedes-Benz, «Skoda» for Škoda, «Opel / Vauxhall» for Opel. The web shows the maker's
spelling (``brandName()`` in ``apps/web/src/lib/fleet.ts``), so a reader types it, and
«Mercedes-Benz EQA» found nothing: ``search_key`` had only the catalogue's «mercedes».

- ``vehicle_brand_name(b)`` is the maker's spelling of a catalogue make, or the make as
  it is when the two agree. It mirrors ``BRAND_NAMES`` in ``fleet.ts``; a test reads
  that map and compares.
- ``vehicle_brand_names()`` lists the map as (catalogue make, maker's spelling), for
  that test and for anyone asking the database what it knows.
- ``vehicles.search_key`` appends the maker's spelling after the catalogue's make when
  they differ: " mercedes mercedes benz eqa 250", " opel vauxhall opel corsa e". Both
  spellings are found; a make that needs no change keeps the key it had.

Both are SQL and neither looks a name up when it runs (``vehicle_brand_name`` has its
body parsed here, the list is plain VALUES), so a restore with an empty search_path
computes the column. PG16 cannot change a generated column's expression, so the
column is dropped and added again, as in 0005. Changing the map later means a new
migration with ``CREATE OR REPLACE FUNCTION`` for both and
``UPDATE vehicles SET search_key = DEFAULT``.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Catalogue make -> the maker's spelling; the same pairs as BRAND_NAMES in fleet.ts.
BRAND_NAMES: dict[str, str] = {
    "Skoda": "Škoda",
    "Mercedes": "Mercedes-Benz",
    "Mini": "MINI",
    "Maxus": "MAXUS",
    "Omoda": "OMODA",
    "Opel / Vauxhall": "Opel",
    "Vinfast": "VinFast",
    "Voyah": "VOYAH",
}

OLD_KEY = (
    "' ' || btrim(regexp_replace("
    "search_fold(brand || ' ' || model || ' ' || coalesce(variant, '')), '[^a-z0-9]+', ' ', 'g'))"
)
NEW_KEY = (
    "' ' || btrim(regexp_replace(search_fold("
    "brand || coalesce(' ' || nullif(vehicle_brand_name(brand), brand), '')"
    " || ' ' || model || ' ' || coalesce(variant, '')), '[^a-z0-9]+', ' ', 'g'))"
)


def _quoted(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _functions() -> tuple[str, str]:
    cases = " ".join(f"WHEN {_quoted(b)} THEN {_quoted(n)}" for b, n in BRAND_NAMES.items())
    rows = ", ".join(f"({_quoted(b)}, {_quoted(n)})" for b, n in BRAND_NAMES.items())
    name = (
        "CREATE FUNCTION vehicle_brand_name(b text) RETURNS text"
        " LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        f" RETURN CASE b {cases} ELSE b END"
    )
    names = (
        "CREATE FUNCTION vehicle_brand_names() RETURNS TABLE (brand text, name text)"
        " LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        f" AS $fn$ VALUES {rows} $fn$"
    )
    return name, names


def _search_key(expression: str) -> None:
    op.drop_column("vehicles", "search_key")
    op.add_column(
        "vehicles",
        sa.Column("search_key", sa.Text(), sa.Computed(expression, persisted=True), nullable=False),
    )


def upgrade() -> None:
    for statement in _functions():
        op.execute(statement)
    _search_key(NEW_KEY)


def downgrade() -> None:
    _search_key(OLD_KEY)
    op.execute("DROP FUNCTION vehicle_brand_names()")
    op.execute("DROP FUNCTION vehicle_brand_name(text)")
