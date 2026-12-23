# 0020. English place names in search

Status: Accepted. Implemented in Φ3-T9.

## Context
ADR 0018 folds every Greek and Greeklish spelling to one key, but an English name is not
a spelling: «Heraklion» folds to `heraklion`, Ηράκλειο to `iraklio`, and no rule should
merge them. On the dev data before this task (`docs/evidence/f3-t9/before.txt`),
«Heraklion» found 37 stations and only 14 of the 106 that «Ηράκλειο» finds; «Athens»
137, 19 of them among the 261 of «Αθήνα»; «Mytilene», «Euboea», «Missolonghi», «Thebes»
and «Chalcidice» found nothing. Only 4 of the 51 English names below found what their
Greek name found. The gap runs both ways, because the feed writes the English names
too: 36 stations write one of the English forms of Heraklion, 25 of them with no
Iraklio anywhere, and 123 say Athens and never Athina.

ADR 0018 suggested a table on the query side only. That fixes «Heraklion» finding the
stations written Ηράκλειο, but not «Ηράκλειο» finding the ones written Heraklion, so
the table is applied to the column as well.

## Decision
**A fixed table in migration 0005.** 44 Greek places with 51 English names: the larger
cities and towns, the islands, Olympus and the regions (Attica, Crete, Macedonia, the
Peloponnese and others), each with the English names in use (Heraklion, Herakleion,
Heraklio, Herakleio, Iraklion; Salonica, Salonika; Kythera, Cythera). Both sides of
each pair are folded by `search_fold` itself when the migration runs, so the table
cannot drift from the fold, and the migration refuses a table where a key is not one
plain word (`[a-z]+`), where an English name folds to a Greek one (it would rewrite
Greek text), or where one English name would belong to two places.

Left out: Greece and Hellas (the country says nothing about where a station is), Melos
(it folds to `melos`, the Greek word μέλος), Greek names for Greek places (Θήρα and
Σαντορίνη, Αχαρνές and Μενίδι: a different question from English), and archaic forms
such as Canea or Candia.

**Two functions.**
- `search_canon(k)` rewrites every whole word of a folded key that is a listed English
  name to the Greek name's key: `(to athens) / corfu` becomes `(to athina) / kerkira`.
  A word inside a word is not touched (`athensville`, `crete2`).
- `search_key(t)` is `search_canon(search_fold(t))` with the English names of every
  Greek name in it appended once: `athina` becomes `athina athens`, `iraklio` becomes
  `iraklio heraklion heraklio iraklion`.

Both are plpgsql, STRICT and IMMUTABLE. A key that holds no listed word returns after
one regex test (`\m(athens|corfu|…)\M`), which is 3,276 of the 4,411 locations; only
the others are split into words and looked up in a jsonb constant. `search_key` calls
the other two schema-qualified, because a plpgsql body resolves names when it runs and
a restore computes the column with an empty search_path. `search_aliases()` returns
the table as (Greek name, English name), for the tests and for anyone asking the
database.

**The column.** `locations.search_text` becomes `search_key(name, address, city)`.
Postgres 16 cannot change a generated column's expression, so the column and
`ix_locations_search_text` are dropped and added again; recomputing the key for the
4,411 dev locations takes about 0.15 s. The downgrade puts back the `search_fold` column and drops the three
functions.

**The query.** `q` goes through `search_canon(search_fold(:q))`, so «Heraklion»,
«HERAKLION», «Herakleion» and «Ηράκλειο» are the same query; both functions are
IMMUTABLE and take a constant, so the planner computes the key before planning and the
two index conditions keep using the trigram index. The English words kept in the
column let the start of a name or a misspelling reach it: «athe» and «Corf» are a LIKE
match on `athens` and `corfu`, «Heraclion» is close enough to `heraklion` for `<%`.
The city rank uses `search_key(l.city)`, so a city the feed wrote as Athens counts as
the city for «Αθήνα», and a station in Patras on the Athens–Patras road comes after
every station in Athens. Still one statement, nothing set per session (ADR 0019).

## Consequences
- After the migration every one of the 51 English names finds exactly the stations its
  Greek name finds (`docs/evidence/f3-t9/after.txt`): «Αθήνα» and «Athens» 377 each,
  «Ηράκλειο» and the five English forms 128, «Κέρκυρα» and «Corfu» 54. The integration
  tests seed one station per name in the table and one per English name and require
  the same answer for both, through the API.
- The Greek genitive Πάτρας folds to `patras`, the English Patras, so «Ε.Ο. Πάτρας -
  Αθήνας» is read as naming Patra. It does, so the merge is right, but it is the one
  case in the data where a Greek word, not an English one, is rewritten. Someone adding
  a name should check the same: does the English key also fold out of a Greek word?
- A region finds the stations whose text names it, not the stations in it: «Crete»
  finds the 65 that say Κρήτη or Crete anywhere, not every station on the island.
  Search matches words, not places on the map. A literal word can also be a business:
  «Olympus» finds hotels called Olympus near Litochoro, and «Epirus» a company in
  Athens. Both were looked at in the dev data and kept.
- Cost: computing the column over every location goes from about 130 to about 230 ms
  (29 to 52 µs a row), paid once per write by the sync worker. Ranking by
  `search_key(l.city)` adds about 9 ms to the largest result set (377 matches for
  «Αθήνα»: 13 → 22 ms execution, `docs/evidence/f3-t9/cost.txt`); a stored city key
  would remove it if that ever matters.
- Changing the table later is a new migration: `CREATE OR REPLACE FUNCTION` for
  `search_canon`, `search_key` and `search_aliases`, then `UPDATE locations SET
  search_text = DEFAULT`. Editing 0005 in place would leave databases that already ran
  it with the old table.
- The trigram neighbours of ADR 0018 stay: «Θεσσαλία» (and so «Thessaly») also finds
  the stations in Θεσσαλονίκη, «Χαλκίδα» those in Χαλκιδική, because the words are
  close enough for `<%`. The whole word still ranks first.
