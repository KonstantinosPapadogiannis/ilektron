#!/usr/bin/env bash
# Decision 1 of Φ5 (time charges 60 times too high): freeze the tariffs the cost engine
# prices today, so the engine before and after the fix runs on the same input.
#
# Every tariff on a connector that is not removed (what POST /v1/cost/estimate can price),
# with its elements and min/max price exactly as the cost router passes them, plus its
# reach over visible stations (publish, not test, not removed). "timed" marks a tariff with
# a TIME or PARKING_TIME component, "paid_time" one whose time component has a price above
# zero: the only tariffs whose totals the fix can change. Their station and connector lists
# are kept; the others carry counts only. Writes snapshot.json next to this script.
set -euo pipefail
OUT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At -v ON_ERROR_STOP=1 \
  > "$OUT/snapshot.json" <<'SQL'
WITH visible AS (
  SELECT ct.tariff_id, ct.position, c.id AS connector_id, c.standard, c.power_type, c.kw,
         l.id AS location_id, l.name, l.city,
         coalesce(o.name_raw, o.country_code || '-' || o.party_id) AS operator
  FROM connector_tariffs ct
  JOIN connectors c ON c.id = ct.connector_id AND c.removed_at IS NULL
  JOIN evses e ON e.id = c.evse_id AND e.removed_at IS NULL
  JOIN locations l ON l.id = e.location_id
   AND l.publish AND NOT l.is_test AND l.removed_at IS NULL
  JOIN operators o ON o.id = l.operator_id
),
priced AS (
  SELECT DISTINCT ct.tariff_id
  FROM connector_tariffs ct
  JOIN connectors c ON c.id = ct.connector_id AND c.removed_at IS NULL
),
timed AS (
  SELECT t.id
  FROM tariffs t
  WHERE EXISTS (
    SELECT 1
    FROM jsonb_array_elements(t.elements) el,
         jsonb_array_elements(el -> 'price_components') pc
    WHERE pc ->> 'type' IN ('TIME', 'PARKING_TIME')
  )
),
paid_time AS (
  SELECT t.id
  FROM tariffs t
  WHERE EXISTS (
    SELECT 1
    FROM jsonb_array_elements(t.elements) el,
         jsonb_array_elements(el -> 'price_components') pc
    WHERE pc ->> 'type' IN ('TIME', 'PARKING_TIME') AND (pc ->> 'price')::numeric > 0
  )
)
SELECT jsonb_pretty(jsonb_build_object(
  'snapshot_at', to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
  'source', 'dev database (ilektron-db-1), tariffs on connectors that are not removed',
  'tariffs', (
    SELECT jsonb_agg(jsonb_build_object(
      'id', t.id,
      'type', t.type,
      'currency', t.currency,
      'elements', t.elements,
      'min_price', t.raw -> 'min_price',
      'max_price', t.raw -> 'max_price',
      'timed', t.id IN (SELECT id FROM timed),
      'paid_time', t.id IN (SELECT id FROM paid_time),
      'operators', (SELECT jsonb_agg(DISTINCT v.operator) FROM visible v WHERE v.tariff_id = t.id),
      'visible_stations', (SELECT count(DISTINCT v.location_id) FROM visible v WHERE v.tariff_id = t.id),
      'visible_connectors', (SELECT count(DISTINCT v.connector_id) FROM visible v WHERE v.tariff_id = t.id),
      'stations', CASE WHEN t.id IN (SELECT id FROM paid_time) THEN (
        SELECT jsonb_agg(s ORDER BY s ->> 'id')
        FROM (
          SELECT DISTINCT jsonb_build_object(
            'id', v.location_id, 'name', v.name, 'city', v.city, 'operator', v.operator,
            'connectors', (
              SELECT jsonb_agg(jsonb_build_object(
                'id', w.connector_id, 'standard', w.standard, 'power_type', w.power_type,
                'kw', w.kw, 'position', w.position) ORDER BY w.connector_id)
              FROM visible w
              WHERE w.tariff_id = t.id AND w.location_id = v.location_id
            )) AS s
          FROM visible v
          WHERE v.tariff_id = t.id
        ) x
      ) END
    ) ORDER BY t.id)
    FROM tariffs t
    WHERE t.id IN (SELECT tariff_id FROM priced)
  )
));
SQL
python3 - "$OUT/snapshot.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
t = d["tariffs"]
timed = [x for x in t if x["timed"]]
paid = [x for x in t if x["paid_time"]]
print(f'snapshot {d["snapshot_at"]}: {len(t)} tariffs, {sum(x["visible_stations"] > 0 for x in t)} '
      f'on visible stations; {len(timed)} with a TIME or PARKING_TIME component, '
      f'{len(paid)} of them priced above zero ({", ".join(str(x["id"]) for x in paid)})')
PY
