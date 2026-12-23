#!/usr/bin/env bash
# Φ3-T7 live check through Caddy (:8740) on the dev database (the feed as of 23/12/2026).
B=http://127.0.0.1:8740/api/v1
PSQL="docker compose -f infra/compose.yaml exec -T db psql -U ilektron -d ilektron -X -q"

# Prints the top $2 results of q=$1 (id, city, name) and a digest of the full list.
top() {
  curl -s --compressed -G "$B/search" --data-urlencode "q=$1" --data-urlencode "limit=100" |
    python3 -c '
import hashlib, json, sys
q, n = sys.argv[1], int(sys.argv[2])
items = json.load(sys.stdin)["items"]
ids = [i["id"] for i in items]
digest = hashlib.sha256("\n".join(ids).encode()).hexdigest()[:12]
print(f"q={q!r}: {len(ids)} results, list digest {digest}")
for i in items[:n]:
    print("  %-46s %-24r %r" % (i["id"], i["city"], i["name"]))
' "$1" "$2"
}

echo "## 0. before and after: the T1 ILIKE on the raw columns against the new match (no limit)"
$PSQL <<'SQL'
WITH v AS (SELECT * FROM locations WHERE publish AND NOT is_test AND removed_at IS NULL)
SELECT x.q,
       count(*) FILTER (WHERE name ILIKE '%' || x.q || '%' OR address ILIKE '%' || x.q || '%'
                           OR city ILIKE '%' || x.q || '%') AS t1_ilike,
       count(*) FILTER (WHERE search_fold(x.q) <% search_text
                           OR search_text LIKE '%' || search_fold(x.q) || '%') AS t7_match
FROM (VALUES ('Ηράκλειο'), ('ηρακλειο'), ('irakleio'), ('iraklio'),
             ('Mytilini'), ('μυτιληνη')) x(q), v
GROUP BY x.q ORDER BY x.q;
SQL
echo
echo "## 1. Heraklion, every way it is typed: one list (same count, same digest)"
for q in 'Ηράκλειο' 'ηρακλειο' 'irakleio' 'iraklio' 'ΗΡΑΚΛΕΙΟ' 'IRAKLIO'; do top "$q" 0; done
echo
echo "## 2. the top 12 of that list: stations whose city is Heraklion, whatever the spelling"
top 'iraklio' 12
echo
echo "## 3. Mytilini (plan §10): «Mytilini» and «μυτιληνη» give the same result"
for q in 'Mytilini' 'μυτιληνη' 'Μυτιλήνη' 'mitilini'; do top "$q" 0; done
top 'μυτιληνη' 5
echo
echo "## 4. Greeklish the way people type it"
for q in 'Χανιά' 'xania' 'hania' 'chania'; do top "$q" 0; done
for q in 'Θεσσαλονίκη' 'thessaloniki' 'thesaloniki'; do top "$q" 0; done
echo
echo "## 5. more than one word: the station with every word first"
top 'Lidl Ηράκλειο' 3
top 'σκλαβενιτης μυτιληνη' 3
echo
echo "## 6. the known gap: English exonyms are not folded to the Greek name (ADR 0018)"
top 'Heraklion' 3
top 'Athens' 3
echo "how many stations written with the Greek name each English one misses:"
$PSQL <<'SQL'
WITH v AS (SELECT search_text FROM locations WHERE publish AND NOT is_test AND removed_at IS NULL)
SELECT x.q AS english, x.g AS greek,
       count(*) FILTER (WHERE search_fold(x.q) <% v.search_text
                           OR v.search_text LIKE '%' || search_fold(x.q) || '%') AS found,
       count(*) FILTER (WHERE v.search_text LIKE '%' || search_fold(x.g) || '%') AS with_greek_name,
       count(*) FILTER (WHERE v.search_text LIKE '%' || search_fold(x.g) || '%'
                          AND NOT (search_fold(x.q) <% v.search_text
                                   OR v.search_text LIKE '%' || search_fold(x.q) || '%')) AS missed,
       round(word_similarity(search_fold(x.q), search_fold(x.g))::numeric, 2) AS word_similarity
FROM (VALUES ('Heraklion', 'Ηράκλειο'), ('Athens', 'Αθήνα'), ('Piraeus', 'Πειραιάς'),
             ('Corfu', 'Κέρκυρα'), ('Rhodes', 'Ρόδος')) x(q, g), v
GROUP BY x.q, x.g ORDER BY x.q;
SQL
echo
echo "## 7. a caller's wildcards are matched as they are, not as LIKE patterns"
top '%' 3
top '_' 3
echo
echo "## 8. what q may be"
curl -s -o /dev/null -w "q='   ' -> %{http_code}\n" -G "$B/search" --data-urlencode "q=   "
curl -s -o /dev/null -w "no q -> %{http_code}\n" "$B/search"
Q100=$(python3 -c "print('α' * 100)")
Q101=$(python3 -c "print('α' * 101)")
curl -s -o /dev/null -w "100 characters -> %{http_code}\n" -G "$B/search" --data-urlencode "q=$Q100"
curl -s -o /dev/null -w "101 characters -> %{http_code}\n" -G "$B/search" --data-urlencode "q=$Q101"
curl -si -G "$B/search" --data-urlencode "q=$Q101" | grep -iE '^content-type'
curl -s -G "$B/search" --data-urlencode "q=$Q101" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['code'], d['status'])"
echo
echo "## 9. time through Caddy, five runs of q=ηρακλειο&limit=25"
for _ in 1 2 3 4 5; do
  curl -s -o /dev/null -w "%{http_code} %{time_total}s\n" -G "$B/search" --data-urlencode "q=ηρακλειο"
done
echo
echo "## 10. the column, the index and the plan the planner picks on its own (4,343 visible rows)"
$PSQL <<'SQL'
SELECT count(*) AS visible FROM locations WHERE publish AND NOT is_test AND removed_at IS NULL;
SELECT id, city, search_text FROM locations
 WHERE id IN ('GR-NRG-S1071', 'GR-LDL-S38404433', 'GR-PPC-Scs32672-L', 'GR-BLK-S465ba1dd-d734-8158-93cc-330000770185')
 ORDER BY id;
SELECT pg_size_pretty(pg_relation_size('ix_locations_search_text')) AS index_size;
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON)
WITH k AS (SELECT search_fold('ηρακλειο') AS q,
                  replace(replace(replace(search_fold('ηρακλειο'), '\', '\\'), '%', '\%'), '_', '\_') AS pattern)
SELECT l.id FROM k, locations l LEFT JOIN brands b ON b.id = l.brand_id
WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL AND k.q <> ''
  AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
         strict_word_similarity(k.q, search_fold(l.city)) DESC,
         word_similarity(k.q, l.search_text) DESC, l.id
LIMIT 25;
SHOW pg_trgm.word_similarity_threshold;
SQL
