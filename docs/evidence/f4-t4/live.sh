#!/usr/bin/env bash
# Φ4-T4 live checks through Caddy (:8740/api) on the dev API (uvicorn --reload), the dev
# database and OSRM (make routing). Writes live.txt and the full plan bodies next to it.
# Section 8 stops OSRM and starts it again.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$ROOT/docs/evidence/f4-t4"
COMPOSE=(docker compose -f "$ROOT/infra/compose.yaml")
API=http://127.0.0.1:8740/api
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD Launch Series: the planner's default
B250E=94766af6-063d-4516-9775-2246a3a01d1d    # Mercedes B 250 e: no DC figures
c() { curl -s --noproxy '*' "$@"; }
plan() {  # name body
  c -o "$OUT/$1.json" -w "HTTP %{http_code}  %{time_total}s  %{size_download} bytes\n" \
    -H 'content-type: application/json' -X POST "$API/v1/handover/plan" -d "$2"
}
summary() {
  python3 - "$OUT/$1.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print("  vehicle:", b["vehicle"]["brand"], b["vehicle"]["model"], b["vehicle"]["variant"],
      "| usable_kwh", b["vehicle"]["usable_kwh"], "| dc_curve_is_default", b["vehicle"]["dc_curve_is_default"])
print("  origin:", b["origin"], "| soc", b["soc_from"], "->", b["soc_to"], "| energy_kwh", b["energy_kwh"],
      "| range_added_km", b["range_added_km"], "| radius_km", b["radius_km"])
print("  plans:", b["plans"], "| weights:", b["weights"])
print("  stations_considered:", b["stations_considered"], "| excluded:", b["excluded"])
print("  assumptions:", b["assumptions"])
print("  road_data:", b["road_data"])
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
def hours(h):
    if h is None:
        return "not given"
    if h["always"]:
        return "always"
    return ", ".join(f'{DAYS[p["weekday"] - 1]} {p["begin"]}-{p["end"]}' for p in h["regular"])
for o in b["options"]:
    s, k, ch, p = o["station"], o["connector"], o["charge"], o["price"]
    price = f'{p["low"]}-{p["high"]} {p["currency"]}' if p else "unknown"
    print(f'  #{o["rank"]} {s["name"]} ({s["city"]}) | {k["socket"]} {k["current"]} {k["kw"]} kW {k["status"]}'
          f' | drive {o["drive"]["minutes"]} min {o["drive"]["metres"]} m | wait {o["wait_minutes"]}'
          f' | charge {ch["minutes"]} min at {ch["kw"]} kW, {ch["kwh_billed"]} kWh billed'
          f' | price {price} | C {o["cost_eur"]} | opening {o["opening"]}')
    print(f'      hours: {hours(s["hours"])}')
e = b["explanation"]
print("  explanation:", None if e is None else e["text"])
PY
}
order() {  # file: the options' station and connector ids, in order
  python3 -c "import json,sys; print([(o['station']['id'], o['connector']['id']) for o in json.load(open(sys.argv[1]))['options']])" "$1"
}
{
echo "# Φ4-T4 live checks, $(date -u +%FT%TZ), through Caddy :8740/api (dev DB, OSRM v26.6.1)"
echo
echo "## 1. Plan: the planner's default, Model Y from ath-airport, 20 -> 80 %, defaults"
plan plan-modely-ath-airport "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}"
summary plan-modely-ath-airport
echo
echo "## 2. Plan: the same, five times, for the time it takes"
for i in 1 2 3 4 5; do plan plan-timing "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}"; done
rm -f "$OUT/plan-timing.json"
echo
echo "## 3. Plan: Model Y from piraeus-port, whose stations carry weekly hours"
plan plan-modely-piraeus-port "{\"vehicle_id\":\"$MODELY\",\"point\":\"piraeus-port\",\"soc_from\":20,\"soc_to\":80}"
summary plan-modely-piraeus-port
echo
echo "## 4. Plan from coordinates, as from the driver's position: Syntagma (OSM node 5374534510)"
plan plan-modely-syntagma-latlon "{\"vehicle_id\":\"$MODELY\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}"
summary plan-modely-syntagma-latlon
echo
echo "## 5. Plan: Mercedes B 250 e (no DC figures) from her-airport, 10 -> 90 %"
plan plan-b250e-her-airport "{\"vehicle_id\":\"$B250E\",\"point\":\"her-airport\",\"soc_from\":10,\"soc_to\":90}"
summary plan-b250e-her-airport
echo "  vehicles in the catalogue with a DC port and no DC curve, the case of a DC plan no_curve:" \
  "$(docker exec ilektron-db-1 psql -U ilektron -d ilektron -Atc "select count(*) from vehicles where cardinality(dc_ports) > 0 and (dc_curve is null or dc_curve = '[]'::jsonb)")"
echo
echo "## 6. Plan errors"
for body in "{\"vehicle_id\":\"00000000-0000-4000-8000-000000000000\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"point\":\"atlantis\",\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"point\":\"ATH Airport\",\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"lat\":37.9755,\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"lat\":23.73567,\"lon\":37.9755,\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":80,\"soc_to\":20}" \
            "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80,\"weights\":{\"vot_eur_h\":\"0\"}}"; do
  echo "  $body"
  echo "  -> $(c -s -w ' [HTTP %{http_code}]' -H 'content-type: application/json' -X POST "$API/v1/handover/plan" -d "$body" | head -c 400)"
done
echo
echo "## 7. The plan is the rank from the point: POST /v1/stations/rank from ath-airport's coordinates"
c -o "$OUT/rank-modely-ath-airport.json" -w "  HTTP %{http_code}  %{time_total}s\n" -H 'content-type: application/json' \
  -X POST "$API/v1/stations/rank" -d "{\"vehicle_id\":\"$MODELY\",\"lat\":37.93605,\"lon\":23.94718,\"soc_from\":20,\"soc_to\":80}"
P=$(order "$OUT/plan-modely-ath-airport.json"); R=$(order "$OUT/rank-modely-ath-airport.json")
echo "  plan options: $P"
echo "  rank options: $R"
[ "$P" = "$R" ] && echo "  same stations and connectors, in the same order" || echo "  DIFFERENT"
rm -f "$OUT/rank-modely-ath-airport.json"
echo
echo "## 8. Plan while OSRM is stopped (docker compose stop osrm), then started again"
SINCE=$(date -u +%FT%TZ)
"${COMPOSE[@]}" stop osrm 2>&1 | sed 's/^/  /'
echo "  -> $(c -w ' [HTTP %{http_code}  %{time_total}s]' -H 'content-type: application/json' -X POST "$API/v1/handover/plan" -d "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}")"
sleep 1
echo "  api log: $("${COMPOSE[@]}" logs --no-log-prefix --since "$SINCE" api 2>&1 | grep -o '"msg": "ranking without roads[^"]*"')"
"${COMPOSE[@]}" start osrm 2>&1 | sed 's/^/  /'
for i in $(seq 1 60); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' ilektron-osrm-1)" = healthy ] && break; sleep 2
done
echo "  osrm: $(docker inspect -f '{{.State.Health.Status}}' ilektron-osrm-1)"
echo "  -> after: $(c -o /dev/null -w 'HTTP %{http_code}  %{time_total}s' -H 'content-type: application/json' -X POST "$API/v1/handover/plan" -d "{\"vehicle_id\":\"$MODELY\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80}")"
} > "$OUT/live.txt" 2>&1
echo done
