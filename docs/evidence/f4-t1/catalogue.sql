-- Φ4-T1: the figures ADR 0022 quotes, on the dev database after the worker's import.
\echo '## rows per source'
SELECT source, count(*) AS rows, count(DISTINCT brand) AS brands,
       count(*) FILTER (WHERE dc_curve IS NULL) AS no_curve,
       count(*) FILTER (WHERE dc_curve_is_default) AS default_curve,
       count(*) FILTER (WHERE variant IS NULL) AS no_variant,
       count(*) FILTER (WHERE obc_kw IS NULL) AS no_obc,
       count(*) FILTER (WHERE dc_max_kw IS NULL) AS no_dc,
       count(*) FILTER (WHERE release_year IS NULL) AS no_year
FROM vehicles GROUP BY source ORDER BY source;
\echo '## size of the table with its indexes'
SELECT count(*) AS rows, pg_size_pretty(pg_total_relation_size('vehicles')) AS total FROM vehicles;
\echo '## the search for «id3», as the router runs it (the filter only)'
EXPLAIN (ANALYZE, COSTS OFF, TIMING ON)
WITH q AS (
    SELECT array_agg(' ' || array_to_string(regexp_split_to_array(w.word, ''), ' ?')) AS patterns
    FROM regexp_split_to_table(search_fold('id3'), '\s+') AS t(token),
        LATERAL (SELECT regexp_replace(t.token, '[^a-z0-9]', '', 'g') AS word) AS w
    WHERE w.word <> ''
)
SELECT v.id FROM vehicles v, q
WHERE q.patterns IS NOT NULL AND v.search_key ~ ALL (q.patterns)
ORDER BY v.brand, v.model, v.variant NULLS FIRST, v.release_year DESC NULLS LAST, v.id
LIMIT 20;
