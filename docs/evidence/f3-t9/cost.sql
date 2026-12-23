-- Φ3-T9: what the alias table costs on the dev database (4,411 locations).
-- docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -X -q < docs/evidence/f3-t9/cost.sql
\timing on
\echo '## the column over every location: search_fold (0004) and search_key (0005), 3 runs each'
SELECT count(search_fold(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
SELECT count(search_fold(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
SELECT count(search_fold(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
SELECT count(search_key(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
SELECT count(search_key(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
SELECT count(search_key(coalesce(name, '') || ' ' || address || ' ' || city)) FROM locations;
\echo '## how many keys hold a listed English or Greek name (the rest return after one regex test)'
SELECT count(*) AS locations,
       count(*) FILTER (WHERE search_key(coalesce(name, '') || ' ' || address || ' ' || city)
                        <> search_fold(coalesce(name, '') || ' ' || address || ' ' || city)) AS changed
FROM locations;
\timing off
\echo '## the search, Αθήνα (377 matches): city ranked by search_fold(city) as in 0004, then by search_key(city)'
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON)
WITH k AS (
    SELECT q, replace(replace(replace(q, '\', '\\'), '%', '\%'), '_', '\_') AS pattern
    FROM (SELECT search_canon(search_fold('Αθήνα')) AS q) AS folded
)
SELECT l.id FROM k, locations l LEFT JOIN brands b ON b.id = l.brand_id
WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL AND k.q <> ''
    AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
         strict_word_similarity(k.q, search_fold(l.city)) DESC,
         word_similarity(k.q, l.search_text) DESC, l.id
LIMIT 25;
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON)
WITH k AS (
    SELECT q, replace(replace(replace(q, '\', '\\'), '%', '\%'), '_', '\_') AS pattern
    FROM (SELECT search_canon(search_fold('Αθήνα')) AS q) AS folded
)
SELECT l.id FROM k, locations l LEFT JOIN brands b ON b.id = l.brand_id
WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL AND k.q <> ''
    AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
         strict_word_similarity(k.q, search_fold(l.city)) DESC,
         word_similarity(k.q, l.search_text) DESC, l.id
LIMIT 25;
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON)
WITH k AS (
    SELECT q, replace(replace(replace(q, '\', '\\'), '%', '\%'), '_', '\_') AS pattern
    FROM (SELECT search_canon(search_fold('Αθήνα')) AS q) AS folded
)
SELECT l.id FROM k, locations l LEFT JOIN brands b ON b.id = l.brand_id
WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL AND k.q <> ''
    AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
         strict_word_similarity(k.q, search_key(l.city)) DESC,
         word_similarity(k.q, l.search_text) DESC, l.id
LIMIT 25;
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON)
WITH k AS (
    SELECT q, replace(replace(replace(q, '\', '\\'), '%', '\%'), '_', '\_') AS pattern
    FROM (SELECT search_canon(search_fold('Αθήνα')) AS q) AS folded
)
SELECT l.id FROM k, locations l LEFT JOIN brands b ON b.id = l.brand_id
WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL AND k.q <> ''
    AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
         strict_word_similarity(k.q, search_key(l.city)) DESC,
         word_similarity(k.q, l.search_text) DESC, l.id
LIMIT 25;
