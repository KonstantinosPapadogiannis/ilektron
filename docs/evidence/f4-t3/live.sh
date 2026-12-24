#!/usr/bin/env bash
# Φ4-T3 live checks through Caddy (:8740/api) on the dev API (uvicorn --reload), the dev
# database and OSRM (make routing). Writes live.txt and the full rank bodies next to it.
# Section 8 stops OSRM and starts it again.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$ROOT/docs/evidence/f4-t3"
COMPOSE=(docker compose -f "$ROOT/infra/compose.yaml")
API=http://127.0.0.1:8740/api
IONIQ5=5cefadb7-a8e5-1f4d-ff3a-532384c19207   # Hyundai IONIQ 5 Long Range AWD
B250E=94766af6-063d-4516-9775-2246a3a01d1d    # Mercedes B 250 e: no DC figures
c() { curl -s --noproxy '*' "$@"; }
rank() {  # name body
  c -o "$OUT/$1.json" -w "HTTP %{http_code}  %{time_total}s  %{size_download} bytes\n" \
    -H 'content-type: application/json' -X POST "$API/v1/stations/rank" -d "$2"
}
summary() {
  python3 - "$OUT/$1.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print("  vehicle:", b["vehicle"]["brand"], b["vehicle"]["model"], b["vehicle"]["variant"],
      "| dc_curve_is_default", b["vehicle"]["dc_curve_is_default"])
print("  origin:", b["origin"], "| soc", b["soc_from"], "->", b["soc_to"], "| energy_kwh", b["energy_kwh"],
      "| radius_km", b["radius_km"])
print("  plans:", b["plans"], "| weights:", b["weights"])
print("  stations_considered:", b["stations_considered"], "| excluded:", b["excluded"])
print("  assumptions:", b["assumptions"])
print("  road_data:", b["road_data"])
for o in b["options"]:
    s, k, ch, p = o["station"], o["connector"], o["charge"], o["price"]
    price = f'{p["low"]}-{p["high"]} {p["currency"]}' if p else "unknown"
    print(f'  #{o["rank"]} {s["name"]} ({s["city"]}) | {k["socket"]} {k["current"]} {k["kw"]} kW {k["status"]}'
          f' | drive {o["drive"]["minutes"]} min {o["drive"]["metres"]} m | wait {o["wait_minutes"]}'
          f' | charge {ch["minutes"]} min at {ch["kw"]} kW, {ch["kwh_billed"]} kWh billed, loss {ch["loss"]}'
          f' | price {price} | C {o["cost_eur"]} | opening {o["opening"]}')
e = b["explanation"]
print("  explanation:", None if e is None else e["text"])
PY
}
{
echo "# Φ4-T3 live checks, $(date -u +%FT%TZ), through Caddy :8740/api (dev DB, OSRM v26.6.1)"
echo
echo "## 1. Rank: IONIQ 5 from Syntagma (OSM node 5374534510), 20 -> 80 %, defaults"
rank rank-ioniq5-syntagma "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}"
summary rank-ioniq5-syntagma
echo
echo "## 2. Rank: the same, five times, for the time it takes"
for i in 1 2 3 4 5; do rank rank-timing "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}"; done
rm -f "$OUT/rank-timing.json"
echo
echo "## 3. Rank: Mercedes B 250 e (no DC figures) from Heraklion Airport (OSM way 6121472)"
rank rank-b250e-heraklion "{\"vehicle_id\":\"$B250E\",\"lat\":35.33707,\"lon\":25.17396,\"soc_from\":10,\"soc_to\":90}"
summary rank-b250e-heraklion
echo
echo "## 4. Rank: a VOT of 0 and 0.30 EUR per km of detour, only CCS, limit 3"
rank rank-ioniq5-weights "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80,\"limit\":3,\"sockets\":[\"T2_COMBO\"],\"weights\":{\"vot_eur_h\":\"0\",\"detour_eur_km\":\"0.30\"}}"
summary rank-ioniq5-weights
echo
echo "## 5. Rank errors"
for body in "{\"vehicle_id\":\"00000000-0000-4000-8000-000000000000\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$IONIQ5\",\"lat\":23.73567,\"lon\":37.9755,\"soc_from\":20,\"soc_to\":80}" \
            "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":80,\"soc_to\":20}"; do
  echo "  $body"
  echo "  -> $(c -s -w ' [HTTP %{http_code}]' -H 'content-type: application/json' -X POST "$API/v1/stations/rank" -d "$body" | head -c 400)"
done
echo
echo "## 6. GET /v1/stations near Syntagma, 2 km, 3 per page: ids (PostGIS ST_DWithin)"
c -w "  HTTP %{http_code}  %{time_total}s\n" -o "$OUT/near-syntagma.json" "$API/v1/stations?near=23.73567,37.9755&radius_km=2&limit=3"
python3 -c "
import json; b = json.load(open('$OUT/near-syntagma.json'))
print('  items:', [s['id'] for s in b['items']], '| next_cursor:', bool(b['next_cursor']))"
echo
echo "## 7. GET /v1/stations errors"
for q in "near=37.9755,23.73567" "near=23.73567,37.9755&bbox=23.7,37.9,23.8,38.0" "radius_km=5" "near=23.73567,37.9755&radius_km=60" "bbox=23.8,37.9,23.7,38.0"; do
  echo "  ?$q -> $(c -w ' [HTTP %{http_code}]' "$API/v1/stations?$q" | head -c 300)"
done
echo
echo "## 8. Rank while OSRM is stopped (docker compose stop osrm), then started again"
SINCE=$(date -u +%FT%TZ)
"${COMPOSE[@]}" stop osrm 2>&1 | sed 's/^/  /'
echo "  -> $(c -w ' [HTTP %{http_code}  %{time_total}s]' -H 'content-type: application/json' -X POST "$API/v1/stations/rank" -d "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}")"
sleep 1
echo "  api log: $("${COMPOSE[@]}" logs --no-log-prefix --since "$SINCE" api 2>&1 | grep -o '"msg": "ranking without roads[^"]*"')"
"${COMPOSE[@]}" start osrm 2>&1 | sed 's/^/  /'
for i in $(seq 1 60); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' ilektron-osrm-1)" = healthy ] && break; sleep 2
done
echo "  osrm: $(docker inspect -f '{{.State.Health.Status}}' ilektron-osrm-1)"
echo "  -> after: $(c -o /dev/null -w 'HTTP %{http_code}  %{time_total}s' -H 'content-type: application/json' -X POST "$API/v1/stations/rank" -d "{\"vehicle_id\":\"$IONIQ5\",\"lat\":37.9755,\"lon\":23.73567,\"soc_from\":20,\"soc_to\":80}")"
} > "$OUT/live.txt" 2>&1
echo done
