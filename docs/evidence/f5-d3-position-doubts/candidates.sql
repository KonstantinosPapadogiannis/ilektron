-- Candidates for decision 3: stations whose point and address may disagree.
-- Three checks, run on the dev database (active stations, not tests):
--   far:   the 60 km check of design/tools/check-positions.py (ids pasted from its log)
--   same:  another station within 5 m whose postal area (first two digits) differs
--   postal: postal area unlike every neighbour within 8 km, with at least 3 neighbours
-- Output: one JSON object per line.
WITH l AS (
  SELECT l.id, l.name, l.address, l.city, l.postal_code, l.geom,
         regexp_replace(coalesce(l.postal_code, ''), '\s', '', 'g') AS pc,
         o.name_raw AS operator
  FROM locations l JOIN operators o ON o.id = l.operator_id
  WHERE l.removed_at IS NULL AND NOT l.is_test
),
v AS (SELECT * FROM l WHERE pc ~ '^[1-8][0-9]{4}$'),
far AS (
  SELECT unnest(ARRAY[
    'GR-EVZ-SMC0000315', 'GR-EVZ-S79381', 'GR-PPC-Scs42080-L', 'GR-PPC-Scs40832-L',
    'GR-NRG-S505', 'GR-WAV-S7810', 'GR-BLK-Sa6bc8a43-cf2a-49cc-8b79-445bd25068cd',
    'GR-EMU-S3676389434246777059413200-L'
  ]) AS id, 'far' AS rule
),
same AS (
  SELECT a.id, 'same' AS rule FROM v a JOIN v b
    ON a.id <> b.id AND ST_DWithin(a.geom, b.geom, 5) AND left(a.pc, 2) <> left(b.pc, 2)
),
nb AS (
  SELECT a.id, count(*) AS n, count(*) FILTER (WHERE left(b.pc, 2) = left(a.pc, 2)) AS same2
  FROM v a JOIN v b ON a.id <> b.id AND ST_DWithin(a.geom, b.geom, 8000)
  GROUP BY a.id
),
postal AS (SELECT id, 'postal' AS rule FROM nb WHERE n >= 3 AND same2 = 0),
c AS (
  SELECT id, string_agg(DISTINCT rule, ',' ORDER BY rule) AS rules
  FROM (SELECT * FROM far UNION ALL SELECT * FROM same UNION ALL SELECT * FROM postal) x
  GROUP BY id
)
SELECT json_build_object(
  'id', l.id, 'name', l.name, 'operator', l.operator, 'address', l.address, 'city', l.city,
  'postal_code', l.postal_code, 'lat', round(ST_Y(l.geom::geometry)::numeric, 6),
  'lon', round(ST_X(l.geom::geometry)::numeric, 6), 'rules', c.rules
)
FROM c JOIN l USING (id) ORDER BY l.operator, l.name, l.id;
