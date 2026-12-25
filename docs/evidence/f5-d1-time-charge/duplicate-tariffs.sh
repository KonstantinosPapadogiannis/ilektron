#!/usr/bin/env bash
# Decision 1 of Φ5, a second side finding of tariff-order.sh: connectors whose feed lists
# the same tariff twice. The collector keeps one tariffs row per content (content_hash),
# so two positions of connector_tariffs point to that row, and the estimate and the
# ranking count it twice.
#
#   docs/evidence/f5-d1-time-charge/duplicate-tariffs.sh | tee docs/evidence/f5-d1-time-charge/duplicate-tariffs.txt
set -euo pipefail
API=http://127.0.0.1:8740/api
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD, as in live.sh
q() { docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At -F' | ' -v ON_ERROR_STOP=1 "$@"; }

echo "# Decision 1 of Φ5, side finding: one tariff listed twice on a connector, $(date -u +%FT%TZ)"
echo
echo "## Connectors that list a tariff at two positions, by location (name | city | operator | connectors)"
q <<'SQL'
WITH dup AS (SELECT DISTINCT connector_id FROM connector_tariffs
             GROUP BY connector_id, tariff_id HAVING count(*) > 1)
SELECT l.name, l.city, o.party_id || ' ' || o.name_raw, count(*)
FROM dup JOIN connectors c ON c.id = dup.connector_id JOIN evses e ON e.id = c.evse_id
JOIN locations l ON l.id = e.location_id LEFT JOIN operators o ON o.id = l.operator_id
GROUP BY 1, 2, 3 ORDER BY 4 DESC, 1;
SQL
echo
echo "## Their tariff lists, by position (tariff ids | connectors)"
q <<'SQL'
WITH dup AS (SELECT DISTINCT connector_id FROM connector_tariffs
             GROUP BY connector_id, tariff_id HAVING count(*) > 1),
lists AS (SELECT ct.connector_id, array_agg(ct.tariff_id ORDER BY ct.position) AS ids
          FROM connector_tariffs ct JOIN dup USING (connector_id) GROUP BY 1)
SELECT ids, count(*) FROM lists GROUP BY 1 ORDER BY 2 DESC;
SQL
echo
echo "## The tariffs in those lists (id | elements)"
q <<'SQL'
SELECT t.id, t.elements FROM tariffs t
WHERE t.id IN (SELECT ct.tariff_id FROM connector_tariffs ct WHERE ct.connector_id IN (
  SELECT connector_id FROM connector_tariffs GROUP BY connector_id, tariff_id HAVING count(*) > 1))
ORDER BY 1;
SQL

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
connector=$(q -c "SELECT min(connector_id) FROM (SELECT connector_id FROM connector_tariffs
                  GROUP BY connector_id, tariff_id HAVING count(*) > 1) d")
echo
echo "## POST /v1/cost/estimate, connector $connector, 30 kWh in 30 min from Monday 28/12/2026 12:00"
curl -s --noproxy '*' -o "$TMP/estimate.json" -X POST "$API/v1/cost/estimate" \
  -H 'content-type: application/json' \
  -d "{\"connector_id\":$connector,\"kwh\":30,\"minutes\":30,\"start_at\":\"2026-12-28T12:00:00+02:00\"}"
python3 - "$TMP/estimate.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print(f"  tariff {b['tariff_id']}: total {b['total']}; multiple_tariffs {b['multiple_tariffs']};"
      f" range_total {b['range_total']}")
for a in b["alternatives"]:
    print(f"  alternative tariff {a['tariff_id']}: total {a['total']}")
PY

echo
echo "## POST /v1/handover/plan from ath-airport, Model Y, 20 -> 80 %: options at those connectors"
q -c "SELECT connector_id, count(DISTINCT tariff_id), count(*) > count(DISTINCT tariff_id)
      FROM connector_tariffs GROUP BY 1" > "$TMP/tariffs.txt"
curl -s --noproxy '*' -o "$TMP/plan.json" -X POST "$API/v1/handover/plan" \
  -H 'content-type: application/json' \
  -d "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80,\"limit\":20}"
python3 - "$TMP/plan.json" "$TMP/tariffs.txt" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
rows = [line.split(" | ") for line in open(sys.argv[2]).read().splitlines()]
distinct = {int(c): int(n) for c, n, _ in rows}
repeated = {int(c) for c, _, twice in rows if twice == "t"}
shown = 0
for o in b["options"]:
    cid = o["connector"]["id"]
    if cid in repeated:
        shown += 1
        p = o["price"]
        print(f"  #{o['rank']} {o['station']['name']}, connector {cid}: price {p['low']}-{p['high']},"
              f" tariffs {p['tariffs']}; different tariffs on the connector: {distinct[cid]}")
print(f"  {shown} of {len(b['options'])} options on such a connector")
PY
