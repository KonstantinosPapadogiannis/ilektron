#!/usr/bin/env bash
# Φ4β-T1 (M19) live checks: the dev API (uvicorn --reload) through Caddy (:8740/api), the
# dev Redis (db 0) and the real MET Norway. At most 2 requests leave for MET: the plan's
# first station and the fit's first stop; a rerun within 3 hours sends none. The figures
# not changing with the weather is test_the_weather_changes_nothing_else_in_the_plan. Writes live.txt and the bodies next to it.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$ROOT/docs/evidence/phi4b-weather"
COMPOSE=(docker compose -f "$ROOT/infra/compose.yaml")
API=http://127.0.0.1:8740/api
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD Launch Series
c() { curl -s --noproxy '*' "$@"; }
post() {  # name path body
  c -o "$OUT/$1.json" -w "HTTP %{http_code}  %{time_total}s\n" \
    -H 'content-type: application/json' -X POST "$API$2" -d "$3"
}
weather() { python3 -c "import json,sys; b=json.load(open(sys.argv[1])); print('  weather:', json.dumps(b['weather'], ensure_ascii=False)); o=(b.get('options') or b.get('stops') or [None])[0]; print('  first:', o and (o['station']['id'], o['station']['lat'], o['station']['lon'], o['arrive_at']))" "$OUT/$1.json"; }
keys() { "${COMPOSE[@]}" exec -T redis sh -c 'for k in $(redis-cli -n 0 --scan --pattern "weather:met:*"); do echo "  $k ttl=$(redis-cli -n 0 ttl $k)"; done'; }
{
echo "## $(date -u +%FT%TZ)"
echo "## 1. plan from ath-airport: the first station's forecast is asked of MET"
post plan-1 /v1/handover/plan "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}"
weather plan-1; keys
echo "## 2. the same plan again: served from Redis (the entry's checked_at is unchanged)"
"${COMPOSE[@]}" exec -T redis sh -c 'redis-cli -n 0 --scan --pattern "weather:met:[0-9]*" | head -1 | xargs redis-cli -n 0 get' | python3 -c "import json,sys; e=json.load(sys.stdin); print('  before: checked_at', e['checked_at'], 'expires', e['expires'], 'last_modified', e['last_modified'])"
post plan-2 /v1/handover/plan "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}"
"${COMPOSE[@]}" exec -T redis sh -c 'redis-cli -n 0 --scan --pattern "weather:met:[0-9]*" | head -1 | xargs redis-cli -n 0 get' | python3 -c "import json,sys; e=json.load(sys.stdin); print('  after:  checked_at', e['checked_at'])"
python3 -c "import json; a,b=(json.load(open('$OUT/plan-%d.json'%i))['weather'] for i in (1,2)); print('  same weather:', a==b)"
echo "## 3. a fit that needs a stop: the forecast at the first stop when the car gets there"
post fit-1 /v1/itineraries/fit "{\"vehicle_id\":\"$MODELY\",\"origin\":{\"lat\":37.9755,\"lon\":23.73567},\"destination\":{\"lat\":40.6401,\"lon\":22.9444},\"soc_from\":60}"
weather fit-1; keys
"${COMPOSE[@]}" exec -T redis sh -c 'redis-cli -n 0 get weather:met:38.66:23.07' | python3 -c "import json,sys; e=json.load(sys.stdin); print('  fit stop entry checked_at', e['checked_at'])"
echo "## 4. the API's log of this run names no coordinate and no MET URL"
"${COMPOSE[@]}" logs --since 5m api 2>&1 | grep -ci "api.met.no\|lat=" | sed 's/^/  matching lines: /'
} 2>&1 | tee "$OUT/live.txt"
