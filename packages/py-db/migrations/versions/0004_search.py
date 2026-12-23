"""Station search: one folded key per location and a trigram index on it (Φ3-T7, ADR 0018).

``pg_trgm`` and ``unaccent`` come from 0001, so nothing here creates an extension and
the downgrade leaves them in place.

``search_fold`` turns Greek, Greeklish and any mix of the two into one Latin key:
accents off, lower case, Greek letters to Latin (ELOT 743), then the spellings that
sound alike merged (ou/u, ei/oi/i/y, ai/e, w/o, ch/kh/x/h, ph/f, mp/b, gk/ng/g) and
double letters collapsed. ``unaccent`` is only STABLE, because its dictionary could
change, so it is called with the dictionary named explicitly and the wrapper is
declared IMMUTABLE, which a generated column and an index need. Changing the function
later means recomputing the column: ``UPDATE locations SET search_text = DEFAULT``.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# ruff: noqa: RUF001 -- Greek letters the fold maps, not look-alike Latin ones.

# Innermost first: unaccent and lower; Greek digraphs, then single letters; the Latin
# merges, which every input goes through, Greek or not; last, double letters.
SEARCH_FOLD = r"""
CREATE FUNCTION search_fold(t text) RETURNS text
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
RETURN regexp_replace(
    replace(replace(replace(replace(replace(replace(replace(
    replace(replace(replace(replace(replace(replace(replace(
        translate(
            replace(replace(replace(replace(replace(replace(replace(
                lower(public.unaccent('public.unaccent'::regdictionary, t)),
                'ου', 'ou'), 'αυ', 'av'), 'ευ', 'ev'), 'ηυ', 'iv'),
                'θ', 'th'), 'χ', 'ch'), 'ψ', 'ps'),
            'αβγδεζηικλμνξοπρσςτυφω', 'avgdeziiklmnxoprsstyfo'),
        'ou', 'u'), 'ei', 'i'), 'oi', 'i'), 'ai', 'e'), 'y', 'i'), 'w', 'o'),
        'ch', 'h'), 'kh', 'h'), 'ph', 'f'), 'ks', 'x'), 'x', 'h'),
        'mp', 'b'), 'gk', 'g'), 'ng', 'g'),
    '([a-z])\1+', '\1', 'g')
"""

SEARCH_TEXT = "search_fold(coalesce(name, '') || ' ' || address || ' ' || city)"
VISIBLE = "publish AND NOT is_test AND removed_at IS NULL"


def upgrade() -> None:
    op.execute(SEARCH_FOLD)
    op.add_column(
        "locations",
        sa.Column(
            "search_text", sa.Text(), sa.Computed(SEARCH_TEXT, persisted=True), nullable=False
        ),
    )
    op.create_index(
        "ix_locations_search_text",
        "locations",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
        postgresql_where=sa.text(VISIBLE),
    )


def downgrade() -> None:
    op.drop_index("ix_locations_search_text", table_name="locations")
    op.drop_column("locations", "search_text")
    op.execute("DROP FUNCTION search_fold(text)")
