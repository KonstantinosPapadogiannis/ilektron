"""Station search: English names of Greek places (Φ3-T9, ADR 0020).

The feed writes Heraklion as often as Ηράκλειο, and people type Athens for Αθήνα.
``search_fold`` (0004) cannot meet them: «heraklion» and «iraklio» are different words.
This migration adds a fixed table of English names (exonyms) and two functions over it:

- ``search_canon(k)`` takes a folded key and rewrites every whole word that is a listed
  English name to the folded Greek name: «parkig navarinu 3 athens» becomes «parkig
  navarinu 3 athina». The search query goes through it, after ``search_fold``.
- ``search_key(t)`` is ``search_canon(search_fold(t))`` with the English names of every
  Greek name in it appended: «athina» becomes «athina athens». ``locations.search_text``
  is this key now, so a station is found by «Αθήνα» and «Athens» whichever way the feed
  wrote it, and also by the start of the English word or a typo in it («athe»,
  «heraclion»), which the trigram match meets on the appended word.
- ``search_aliases()`` lists the table as (Greek name, English name), for tests and
  for anyone asking the database what it knows.

Each key is computed here with ``search_fold`` itself, so the table cannot drift from
the fold. Both functions are plpgsql (STRICT, IMMUTABLE) and leave a key alone after
one regex test unless it holds a listed word; the jsonb lookup runs only then. A
plpgsql body resolves names when it runs, and a restore computes the column with an
empty search_path, so ``search_key`` calls the other two schema-qualified.

PG16 cannot change a generated column's expression, so the column and its index are
dropped and added again. Changing the table later means a new migration with
``CREATE OR REPLACE FUNCTION`` for both and ``UPDATE locations SET search_text =
DEFAULT``.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-23
"""

import json
import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The English name a reader of English maps or guides uses for a Greek place. Left out:
# Greece and Hellas (the whole country, which says nothing about a station), Melos (it
# folds to «melos», the Greek word μέλος), the Greek alternatives Θήρα/Σαντορίνη and
# Αχαρνές/Μενίδι (one Greek name for another, not an English one), and archaic forms
# such as Canea or Candia. Regions find only the stations whose text names them: search
# matches words, not places on the map.
ALIASES: dict[str, tuple[str, ...]] = {
    # Cities and towns
    "Αθήνα": ("Athens",),
    "Πειραιάς": ("Piraeus",),
    "Θεσσαλονίκη": ("Salonica", "Salonika"),
    "Ηράκλειο": ("Heraklion", "Herakleion", "Heraklio", "Herakleio", "Iraklion"),
    "Πάτρα": ("Patras",),
    "Χαλκίδα": ("Chalcis",),
    "Κόρινθος": ("Corinth",),
    "Ναύπλιο": ("Nauplia", "Nauplion"),
    "Σπάρτη": ("Sparta",),
    "Θήβα": ("Thebes",),
    "Μεσολόγγι": ("Missolonghi",),
    "Ελευσίνα": ("Eleusis",),
    "Μυτιλήνη": ("Mytilene",),
    "Μυκήνες": ("Mycenae",),
    "Επίδαυρος": ("Epidaurus",),
    # Islands
    "Ρόδος": ("Rhodes",),
    "Κέρκυρα": ("Corfu",),
    "Ζάκυνθος": ("Zante",),
    "Κεφαλονιά": ("Cephalonia",),
    "Λέσβος": ("Lesbos",),
    "Εύβοια": ("Euboea",),
    "Αίγινα": ("Aegina",),
    "Ιθάκη": ("Ithaca",),
    "Λήμνος": ("Lemnos",),
    "Σαμοθράκη": ("Samothrace",),
    "Ικαρία": ("Icaria",),
    "Ύδρα": ("Hydra",),
    "Κύθηρα": ("Kythera", "Cythera"),
    "Κρήτη": ("Crete",),
    # Mountains and regions
    "Όλυμπος": ("Olympus",),
    "Αττική": ("Attica",),
    "Μακεδονία": ("Macedonia",),
    "Θράκη": ("Thrace",),
    "Θεσσαλία": ("Thessaly",),
    "Ήπειρος": ("Epirus",),
    "Πελοπόννησος": ("Peloponnese",),
    "Κυκλάδες": ("Cyclades",),
    "Δωδεκάνησα": ("Dodecanese",),
    "Μεσσηνία": ("Messenia",),
    "Αχαΐα": ("Achaea",),
    "Αρκαδία": ("Arcadia",),
    "Λακωνία": ("Laconia",),
    "Βοιωτία": ("Boeotia",),
    "Χαλκιδική": ("Chalcidice",),
}

SEARCH_CANON = r"""
CREATE FUNCTION search_canon(k text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE
AS $fn$
BEGIN
    IF k !~ '\m({aliases})\M' THEN
        RETURN k;
    END IF;
    DECLARE
        canon CONSTANT jsonb := '{canon}';
        w text;
        out text := '';
    BEGIN
        -- Words and the text between them, in order; only whole words are looked up.
        FOR w IN SELECT m[1] FROM regexp_matches(k, '\w+|\W+', 'g') AS m LOOP
            out := out || coalesce(canon ->> w, w);
        END LOOP;
        RETURN out;
    END;
END
$fn$
"""

SEARCH_KEY = r"""
CREATE FUNCTION search_key(t text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE
AS $fn$
DECLARE
    k CONSTANT text := public.search_canon(public.search_fold(t));
BEGIN
    IF k !~ '\m({names})\M' THEN
        RETURN k;
    END IF;
    DECLARE
        english CONSTANT jsonb := '{english}';
        w text;
        seen text[] := '{{}}';
        out text := k;
    BEGIN
        -- Each Greek name's English names once, in the order its words come.
        FOR w IN SELECT m[1] FROM regexp_matches(k, '\w+', 'g') AS m LOOP
            IF english ? w AND NOT w = ANY (seen) THEN
                seen := seen || w;
                out := out || ' ' || (english ->> w);
            END IF;
        END LOOP;
        RETURN out;
    END;
END
$fn$
"""

SEARCH_ALIASES = """
CREATE FUNCTION search_aliases() RETURNS TABLE (name text, alias text)
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
AS $fn$ VALUES {rows} $fn$
"""

VISIBLE = "publish AND NOT is_test AND removed_at IS NULL"
SOURCE = "coalesce(name, '') || ' ' || address || ' ' || city"
KEY = re.compile(r"[a-z]+")


def _folded(bind: sa.Connection) -> dict[str, str]:
    every = [*ALIASES, *(a for aliases in ALIASES.values() for a in aliases)]
    rows = bind.execute(
        sa.text("SELECT s, search_fold(s) FROM unnest(CAST(:every AS text[])) AS s"),
        {"every": every},
    )
    return {name: key for name, key in rows}


def _tables(fold: dict[str, str]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """English key -> Greek key, and Greek key -> its English keys in the listed order.

    A key that is not one plain word, or an English name that folds to a Greek name, or
    to the key of two places, would rewrite text it should not: refuse the migration.
    """
    canon: dict[str, str] = {}
    english: dict[str, list[str]] = {}
    for name, aliases in ALIASES.items():
        greek = fold[name]
        if not KEY.fullmatch(greek) or greek in english:
            raise ValueError(f"{name!r} folds to {greek!r}")
        english[greek] = []
        for alias in aliases:
            key = fold[alias]
            if not KEY.fullmatch(key) or canon.get(key, greek) != greek:
                raise ValueError(f"{alias!r} folds to {key!r}")
            canon[key] = greek
            if key not in english[greek]:
                english[greek].append(key)
    if clash := canon.keys() & english.keys():
        raise ValueError(f"English names that fold to a Greek one: {sorted(clash)}")
    return canon, english


def _quoted(name: str) -> str:
    return name.replace("'", "''")


def _search_text(expression: str) -> None:
    op.drop_index("ix_locations_search_text", table_name="locations")
    op.drop_column("locations", "search_text")
    op.add_column(
        "locations",
        sa.Column(
            "search_text", sa.Text(), sa.Computed(expression, persisted=True), nullable=False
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


def upgrade() -> None:
    canon, english = _tables(_folded(op.get_bind()))
    # Keys are [a-z]+ (checked above), so they go into the regex and the JSON unescaped,
    # and the JSON holds no quote that could end the SQL string.
    op.execute(
        SEARCH_CANON.format(aliases="|".join(canon), canon=json.dumps(canon, sort_keys=True))
    )
    op.execute(
        SEARCH_KEY.format(
            names="|".join(english),
            english=json.dumps({k: " ".join(v) for k, v in english.items()}, sort_keys=True),
        )
    )
    rows = ", ".join(
        f"('{_quoted(name)}', '{_quoted(alias)}')"
        for name, aliases in ALIASES.items()
        for alias in aliases
    )
    op.execute(SEARCH_ALIASES.format(rows=rows))
    _search_text(f"search_key({SOURCE})")


def downgrade() -> None:
    _search_text(f"search_fold({SOURCE})")
    op.execute("DROP FUNCTION search_aliases()")
    op.execute("DROP FUNCTION search_key(text)")
    op.execute("DROP FUNCTION search_canon(text)")
