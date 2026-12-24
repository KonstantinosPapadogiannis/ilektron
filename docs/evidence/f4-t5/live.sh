#!/usr/bin/env bash
# Φ4-T5 (M3) live checks through Caddy (:8740/api) on the dev API (uvicorn --reload), the
# dev database and OSRM (make routing). Writes live.txt and the full fit bodies next to it.
# Section 7 stops OSRM and starts it again.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$ROOT/docs/evidence/f4-t5"
COMPOSE=(docker compose -f "$ROOT/infra/compose.yaml")
API=http://127.0.0.1:8740/api
OSRM=http://127.0.0.1:8714
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD Launch Series
B250E=94766af6-063d-4516-9775-2246a3a01d1d    # Mercedes B 250 e: no DC figures
SYNTAGMA='{"lat":37.9755,"lon":23.73567}'
THESSALONIKI='{"lat":40.6401,"lon":22.9444}'    # Πλατεία Αριστοτέλους
PIRAEUS='{"lat":37.9420,"lon":23.6434}'
HERAKLION='{"lat":35.3387,"lon":25.1442}'
AIRPORT='{"lat":37.93605,"lon":23.94718}'
c() { curl -s --noproxy '*' "$@"; }
fit() {  # name body
  c -o "$OUT/$1.json" -w "HTTP %{http_code}  %{time_total}s  %{size_download} bytes\n" \
    -H 'content-type: application/json' -X POST "$API/v1/itineraries/fit" -d "$2"
}
summary() {
  python3 - "$OUT/$1.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
v = b["vehicle"]
print("  vehicle:", v["brand"], v["model"], v["variant"], "| usable_kwh", v["usable_kwh"],
      "| consumption", v["consumption_kwh_100km"])
print("  route:", b["route"], "| ferry:", b["ferry"])
if b["note"]:
    print("  note (el):", b["note"]["el"])
print("  soc_from", b["soc_from"], "| settings:", {k: x for k, x in b["settings"].items() if k != "corridor_source"})
print("  corridor_source:", b["settings"]["corridor_source"]["title"], b["settings"]["corridor_source"]["url"])
print("  needed_kwh", b["needed_kwh"], "| available_kwh", b["available_kwh"], "| fits", b["fits"],
      "| shortfall_kwh", b["shortfall_kwh"], "| reach_km", b["reach_km"], "| arrival_soc", b["arrival_soc"])
print("  stations_considered:", b["stations_considered"], "| excluded:", b["excluded"])
print("  assumptions:", b["assumptions"])
for s in b["stops"] or []:
    st, k, ch, p = s["station"], s["connector"], s["charge"], s["price"]
    price = f'{p["low"]}-{p["high"]} {p["currency"]}' if p else "unknown"
    print(f'  #{s["rank"]} {st["name"]} ({st["city"]}) | {k["socket"]} {k["current"]} {k["kw"]} kW {k["status"]}'
          f' | from start {s["from_start"]["minutes"]} min {s["from_start"]["metres"]} m'
          f' | detour {s["detour"]["minutes"]} min {s["detour"]["metres"]} m | wait {s["wait_minutes"]}'
          f' | charge {ch["minutes"]} min at {ch["kw"]} kW | price {price} | C {s["cost_eur"]}'
          f' | then {s["then_km"]} km, fits {s["then_fits"]}')
PY
}
{
echo "# Φ4-T5 live checks, $(date -u +%FT%TZ), through Caddy :8740/api (dev DB, OSRM v26.6.1)"
echo
echo "## 0. How OSRM's car profile marks a ferry: Piraeus -> Heraklion, the steps not driven"
c "$OSRM/route/v1/driving/23.6434,37.9420;25.1442,35.3387?overview=false&steps=true" | python3 -c "
import json, sys
r = json.load(sys.stdin)['routes'][0]
print('  route', r['distance'], 'm', r['duration'], 's')
for s in (s for l in r['legs'] for s in l['steps']):
    if s['mode'] != 'driving':
        print('  step mode', s['mode'], '|', s['distance'], 'm |', s['name'], '| starts at', s['maneuver']['location'])
"
echo
echo "## 1. Model Y, Syntagma -> Thessaloniki, 90 %: short of energy, stops along the corridor"
fit fit-modely-ath-skg "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$THESSALONIKI,\"soc_from\":90}"
summary fit-modely-ath-skg
echo
echo "## 2. Model Y, Piraeus -> Heraklion, 80 %: a ferry, the fit stops at the port"
fit fit-modely-pir-her "{\"vehicle_id\":\"$MODELY\",\"origin\":$PIRAEUS,\"destination\":$HERAKLION,\"soc_from\":80}"
summary fit-modely-pir-her
echo
echo "## 3. Model Y, Syntagma -> Athens airport, 40 %: fits"
fit fit-modely-ath-airport "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":40}"
summary fit-modely-ath-airport
echo
echo "## 4. B 250 e (no DC figures), Syntagma -> Thessaloniki, 100 %: AC stops only"
fit fit-b250e-ath-skg "{\"vehicle_id\":\"$B250E\",\"origin\":$SYNTAGMA,\"destination\":$THESSALONIKI,\"soc_from\":100}"
summary fit-b250e-ath-skg
echo
echo "## 5. Section 1 five times, for the time it takes"
for i in 1 2 3 4 5; do fit fit-timing "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$THESSALONIKI,\"soc_from\":90}"; done
rm -f "$OUT/fit-timing.json"
echo
echo "## 6. Problems"
for body in \
  "{\"vehicle_id\":\"00000000-0000-4000-8000-000000000000\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":40}" \
  "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":10}" \
  "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$SYNTAGMA,\"soc_from\":40}" \
  "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":40,\"weights\":{}}"; do
  c -w "  HTTP %{http_code}\n" -H 'content-type: application/json' -X POST "$API/v1/itineraries/fit" -d "$body" \
    | python3 -c "import sys; t=sys.stdin.read(); import json; b,_,s=t.rpartition('}'); print('  ', json.loads(b+'}').get('code'), s.strip())"
done
echo
echo "## 7. OSRM stopped: 503 routing_unavailable, then back"
"${COMPOSE[@]}" stop osrm >/dev/null 2>&1
fit fit-osrm-down "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":40}"
python3 -c "import json; b=json.load(open('$OUT/fit-osrm-down.json')); print('  ', b['status'], b['code'], b['instance'])"
rm -f "$OUT/fit-osrm-down.json"
"${COMPOSE[@]}" start osrm >/dev/null 2>&1
for i in $(seq 1 30); do c -o /dev/null "$OSRM/nearest/v1/driving/23.7,37.9" && break; sleep 1; done
fit fit-osrm-back "{\"vehicle_id\":\"$MODELY\",\"origin\":$SYNTAGMA,\"destination\":$AIRPORT,\"soc_from\":40}"
rm -f "$OUT/fit-osrm-back.json"
} > "$OUT/live.txt" 2>&1
