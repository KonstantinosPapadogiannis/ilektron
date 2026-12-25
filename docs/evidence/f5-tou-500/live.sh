#!/usr/bin/env bash
# The dev API (container ilektron-api-1, uvicorn --reload on the working tree, dev
# database) through Caddy :8740/api, for four real single-tariff connectors, before
# and after the fix. Read-only: nothing is written to the dev database.
#
# Usage, from the repo root: docs/evidence/f5-tou-500/live.sh before|after
# Writes <label>/live.json and <label>/live.txt.
set -euo pipefail

label=${1:?usage: live.sh before|after}
here=$(cd "$(dirname "$0")" && pwd)
out="$here/$label"
mkdir -p "$out"
API=http://127.0.0.1:8740/api
c() { curl -s --noproxy '*' "$@"; }

# Connector: what its one tariff prices, and the station's zone in the registry.
#    1  ENERGY                          Europe/Athens
# 1753  ENERGY+FLAT+PARKING_TIME+TIME   Europe/Sofia
# 2773  ENERGY+FLAT                     Europe/Athens
# 2768  FLAT+TIME                       Europe/Athens
connectors=(1 1753 2773 2768)
starts=("2026-12-17T22:30:00+02:00" "2026-12-17T20:30:00Z")

{
  echo "dev API $label the fix: $(date -u +%FT%TZ) ($(TZ=Europe/Athens date +'%d/%m %H:%M') Athens)"
  echo "the code the container runs:"
  docker exec -i ilektron-api-1 python - <<'PY'
import inspect

from ilektron_api.cost import router
from ilektron_api.domain.tariffs import engine

src = inspect.getsource(router)
print("  cost/router.py converts start_at to the station zone:", "zone_of" in src)
print("  engine.py compares .timetz():", ".timetz()" in inspect.getsource(engine))
PY
  echo "last dynamic sync: $(docker exec ilektron-db-1 psql -U ilektron -d ilektron -Atc \
    "select id || ' ' || to_char(started_at at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"')
     from sync_runs where feed = 'dynamic' and outcome in ('ok', 'not_modified')
     order by id desc limit 1")"
  echo
  printf '%-9s %-26s %4s  %6s  %6s  %s\n' connector start_at HTTP net total breakdown
} > "$out/live.txt"

echo "[" > "$out/live.json"
first=1
for id in "${connectors[@]}"; do
  for start in "${starts[@]}"; do
    body=$(printf '{"connector_id": %s, "kwh": "20", "minutes": 60, "parking_minutes": 15, "start_at": "%s"}' "$id" "$start")
    resp=$(c -w '\n%{http_code}' -H 'content-type: application/json' -d "$body" "$API/v1/cost/estimate")
    code=${resp##*$'\n'}
    json=${resp%$'\n'*}
    [ $first -eq 1 ] || echo "," >> "$out/live.json"
    first=0
    printf '{"request": %s, "status": %s, "body": %s}' "$body" "$code" "$json" >> "$out/live.json"
    echo "$json" | python3 -c "
import json, sys
b = json.load(sys.stdin)
parts = ' '.join(f\"{x['type']}={x['amount']}\" for x in b.get('breakdown', []))
print(f\"{$id:<9} {'$start':<26} {$code:>4}  {b.get('net', '-'):>6}  {b.get('total', '-'):>6}  {parts or b.get('code', '')}\")
" >> "$out/live.txt"
  done
done
echo "]" >> "$out/live.json"
python3 -c "
import json, sys
p = sys.argv[1]
data = json.load(open(p, encoding='utf-8'))
open(p, 'w', encoding='utf-8').write(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
" "$out/live.json"
cat "$out/live.txt"
