# 0018. Station search: one folded key and trigram ranking

Status: Accepted. Implemented in Φ3-T7.

## Context
`GET /api/v1/search` has to find a station by name, address or city with or without
accents and in Greeklish (plan Φ3: "trigram and unaccent, and a transliteration table
for Greeklish"; §10: «Mytilini» and «μυτιληνη» give the same result). The feed itself
is no more consistent than the people typing: on 23/12/2026 it writes Heraklion as
ΗΡΑΚΛΕΙΟ, Ηράκλειο, IRAKLEIO, Irakleio and Iraklio, among others, Mytilene as ΜΥΤΙΛΗΝΗ, Mytilini and
Mitilini. The T1 handler ran `ILIKE '%q%'` on the raw columns, so the answer depended on
the spelling: «Ηράκλειο» found 11 stations, «ηρακλειο» 31, «irakleio» 34 and «iraklio»
22, out of the 106 the new search finds for each, and they came back by id.

## Decision
**One fold for both sides.** `search_fold(text)` (migration 0004) maps Greek, Greeklish
and any mix of the two to one Latin key, in this order: `unaccent` and `lower`; the
Greek digraphs ου, αυ, ευ, ηυ and the letters θ, χ, ψ; the other Greek letters one to
one, after ELOT 743; then merges that every input goes through, Greek or Latin, for
spellings that sound alike: ou→u; ei, oi, y→i; ai→e; w→o; ch, kh, x→h; ph→f; ks→x;
mp→b; gk, ng→g; last, double letters collapse. «Ηράκλειο», «IRAKLEIO» and «iraklio» all
become `iraklio`; «Χανιά», «Chania», «xania» and «hania» become `hania`. This function
is the plan's transliteration table, written where the index can use it.

**IMMUTABLE on purpose.** `unaccent` is STABLE because its dictionary could change. The
wrapper names the dictionary (`public.unaccent`) and is declared IMMUTABLE, which a
generated column and an index require. If the function or the dictionary ever changes,
the column has to be recomputed: `UPDATE locations SET search_text = DEFAULT`.

**A stored generated column, not an expression index.** `locations.search_text` holds
`search_fold(coalesce(name, '') || ' ' || address || ' ' || city)` and is written by
Postgres, so the collector's upserts are unchanged and nothing else can set it. The
fold runs once per write, not once per row per query, and the ORM model describes it
(`Computed`), so `alembic check` keeps comparing model and schema. `concat_ws` is not
used because it is only STABLE.

**A GIN trigram index** (`gin_trgm_ops`) on `search_text`, partial on the visible
stations (`publish AND NOT is_test AND removed_at IS NULL`), like `ix_locations_visible`.
808 kB on the current 4,343 rows.

**Matching.** `q` is folded inside the query. A station matches if one of its words is
close to `q` (`<%`, word_similarity at pg_trgm's default threshold, 0.6) or if `q`
appears in it as it is (`LIKE`, for short or partial input, with `%`, `_` and `\`
escaped). Both halves are served by the index: the plan is a BitmapOr of two scans of
`ix_locations_search_text` (3 ms on the dev data, `docs/evidence/f3-t7/live.txt`). The
threshold is not set per session: `SET` would be a second statement, and every endpoint
runs one (Φ3-T8).

**Ranking.** strict_word_similarity of `q` with the whole text first, so a run of whole
words beats a near word (Ηρακλείτσα comes after every station in Heraklion); then with
the city alone, so for «iraklio» the 70 stations whose city carries the word (64 in
Heraklion, written six ways, five in Neo Irakleio, one in Agia Pelagia) come before the
four that only have it in a name or a road («1 Km Moires-Irakleio»); then
word_similarity; then the id, so the order and every `limit` are stable.

**What `q` may be.** 1 to 100 characters with at least one that is not a space;
otherwise 422 `validation_failed`. Runs of spaces become one before the fold. A fold
that comes out empty (only combining accents) matches nothing.

## Consequences
- English exonyms are not Greek spellings and do not fold to them. On the dev data,
  «Heraklion» finds 37 stations and misses 63 of the 74 written Ηράκλειο or Iraklio
  (word_similarity 0.40); «Athens» misses 130 of 142, «Rhodes» 68 of 83, «Corfu» 34 of
  43, «Piraeus» 24 of 27. The other way round too: two stations give their city as
  «Herakleion», and «iraklio» reaches one of them, only through its address. A small
  alias table on the query side (Heraklion → Iraklio, Athens → Athina, Corfu → Kerkyra,
  …) would close the gap without touching the column. ADR 0020 closes it with a table
  applied to the column too, because the feed writes the English names as well.
- ξ and χ fold to the same `h`, as do «ks» and «x», because Greeklish writes both
  letters as «x»: «xania» has to find Χανιά and «xanthi» Ξάνθη. Two names that differ
  only in that letter get the same key and rank as equals.
- Results depend on the server's `pg_trgm.word_similarity_threshold`. A change to it in
  postgresql.conf changes what search finds; the integration tests run at the default.
- The fold is lossy by design. The key is never shown; responses carry the station's
  own name, address and city.
