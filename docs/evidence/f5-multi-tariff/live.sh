#!/usr/bin/env bash
# The dev API (container ilektron-api-1, uvicorn --reload on the working tree, dev
# database) through Caddy :8740/api, and the dev database, before and after the
# multi-tariff change. Read-only: the script writes nothing to the database; the rows it
# reads are the ones the worker (ilektron-worker-1) wrote at its last dynamic sync.
#
# Usage, from the repo root: docs/evidence/f5-multi-tariff/live.sh before|after
# Writes <label>/live.txt, <label>/estimates.json and <label>/plan.json.
set -euo pipefail

label=${1:?usage: live.sh before|after}
here=$(cd "$(dirname "$0")" && pwd)
out="$here/$label"
mkdir -p "$out"
API=http://127.0.0.1:8740/api
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD, the planner's default
START=2026-12-28T12:00:00+02:00                # Monday, so no weekend or night price is in play
c() { curl -s --noproxy '*' "$@"; }
q() { docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At -F' | ' -v ON_ERROR_STOP=1 "$@"; }

# Fixed connectors, picked on 25/12 09:05Z by the order of their tariffs in the dev
# database then; the order is whatever the last sync wrote, and is printed with each.
#    72  DEI Blue       {2,3}       145  DEI Blue       {3,2}
#  6229  DEI Blue       {87,32}    6230  DEI Blue       {32,87}
#  6530  ZAP Taxi Club  {90,89,90} 6532  ZAP Taxi Club  {89,90,90}  6539 {90,90,89}
#  4671  PlugQ Roaming  {37,36}    4717  PlugQ Roaming  {36,37}
#  9525  EVZIIIN        {26,27}       1  one tariff, the control
connectors=(72 145 6229 6230 6530 6532 6539 4671 4717 9525 1)

{
  echo "dev API and database $label the change: $(date -u +%FT%TZ) ($(TZ=Europe/Athens date +'%d/%m %H:%M') Athens)"
  echo "the code the API container runs:"
  docker exec -i ilektron-api-1 python - <<'PY'
import inspect

from ilektron_api.cost import router

src = inspect.getsource(router)
print("  cost/router.py orders by position:", "ORDER BY ct.position" in src)
print("  cost/router.py puts the dearest on top:", "_dearest_first" in src)
PY
  echo
  echo "## The last dynamic sync that wrote links (id | started | links | added | removed | duplicates)"
  q -c "select id, to_char(started_at at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'),
               counts->>'tariff_links', counts->>'tariff_links_added',
               counts->>'tariff_links_removed', coalesce(counts->>'tariff_links_duplicates', 'not counted')
        from sync_runs where feed = 'dynamic' and outcome = 'ok' and counts ? 'tariff_links'
        order by id desc limit 1"
  echo
  echo "## Connectors that link one tariff at two positions (connectors | extra links)"
  q -c "select count(distinct connector_id), coalesce(sum(n - 1), 0) from (
          select connector_id, count(*) as n from connector_tariffs
          group by connector_id, tariff_id having count(*) > 1) d"
  echo
  echo "## Visible connectors with more than one link, by operator and tariff list in position order"
  q <<'SQL'
WITH lists AS (
  SELECT ct.connector_id, array_agg(ct.tariff_id ORDER BY ct.position) AS ids
  FROM connector_tariffs ct JOIN connectors c ON c.id = ct.connector_id AND c.removed_at IS NULL
  GROUP BY 1 HAVING count(*) > 1)
SELECT o.name_raw, ids, count(*)
FROM lists l JOIN connectors c ON c.id = l.connector_id JOIN evses e ON e.id = c.evse_id
JOIN locations loc ON loc.id = e.location_id LEFT JOIN operators o ON o.id = loc.operator_id
WHERE loc.publish AND NOT loc.is_test
GROUP BY 1, 2 ORDER BY 1, 3 DESC;
SQL
  echo
  echo "## POST /v1/cost/estimate, 30 kWh in 45 min from $START"
  printf '%-9s %-14s %-12s %4s  %-7s %7s  %-17s %s\n' \
    connector operator "links" HTTP tariff total range_total alternatives
} > "$out/live.txt"

echo "[" > "$out/estimates.json"
first=1
for id in "${connectors[@]}"; do
  links=$(q -c "select '{' || string_agg(tariff_id::text, ',' order by position) || '}'
                from connector_tariffs where connector_id = $id")
  operator=$(q -c "select coalesce(o.name_raw, '-') from connectors c join evses e on e.id = c.evse_id
                   join locations l on l.id = e.location_id left join operators o on o.id = l.operator_id
                   where c.id = $id")
  body=$(printf '{"connector_id": %s, "kwh": "30", "minutes": 45, "start_at": "%s"}' "$id" "$START")
  resp=$(c -w '\n%{http_code}' -H 'content-type: application/json' -d "$body" "$API/v1/cost/estimate")
  code=${resp##*$'\n'}
  json=${resp%$'\n'*}
  [ $first -eq 1 ] || echo "," >> "$out/estimates.json"
  first=0
  printf '{"request": %s, "links": "%s", "status": %s, "body": %s}' "$body" "$links" "$code" "$json" \
    >> "$out/estimates.json"
  echo "$json" | python3 -c "
import json, sys
b = json.load(sys.stdin)
rng = '-'.join(b['range_total']) if b.get('range_total') else '-'
alts = ', '.join(f\"{a['tariff_id']}:{a['total']}\" for a in b.get('alternatives', [])) or '-'
print(f\"{$id:<9} {'$operator'[:14]:<14} {'$links':<12} {$code:>4}  {b.get('tariff_id', '-')!s:<7} {b.get('total', '-'):>7}  {rng:<17} {alts}\")
" >> "$out/live.txt"
done
echo "]" >> "$out/estimates.json"

c -o "$out/plan.json" -H 'content-type: application/json' -X POST "$API/v1/handover/plan" \
  -d "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80,\"limit\":20}"
q -c "select connector_id, count(*), count(distinct tariff_id) from connector_tariffs group by 1" \
  > "$out/links.tmp"
{
  echo
  echo "## POST /v1/handover/plan from ath-airport, Model Y, 20 -> 80 %: options with more than one link"
  python3 - "$out/plan.json" "$out/links.tmp" <<'PY'
import json
import sys

b = json.load(open(sys.argv[1], encoding="utf-8"))
links = {}
for line in open(sys.argv[2], encoding="utf-8").read().splitlines():
    cid, n, distinct = line.split(" | ")
    links[int(cid)] = (int(n), int(distinct))
shown = 0
for o in b["options"]:
    cid = o["connector"]["id"]
    n, distinct = links.get(cid, (0, 0))
    if n > 1:
        shown += 1
        p = o["price"]
        print(f"  #{o['rank']} {o['station']['name']}, connector {cid}: price {p['low']}-{p['high']},"
              f" tariffs {p['tariffs']}; links {n}, different tariffs {distinct}")
print(f"  {shown} of {len(b['options'])} options on a connector with more than one link")
PY
} >> "$out/live.txt"
rm -f "$out/links.tmp"

for f in estimates plan; do
  python3 -c "
import json, sys
p = sys.argv[1]
data = json.load(open(p, encoding='utf-8'))
open(p, 'w', encoding='utf-8').write(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
" "$out/$f.json"
done
cat "$out/live.txt"
