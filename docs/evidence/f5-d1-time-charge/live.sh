#!/usr/bin/env bash
# Decision 1 of Φ5: the same requests to the dev API (uvicorn --reload on the working tree,
# dev database, OSRM) through Caddy :8740/api, once before the fix and once after it.
#
#   docs/evidence/f5-d1-time-charge/live.sh before|after
#
# Writes <label>/live.txt and every response body into <label>/, each body with a final
# newline as the repo's end-of-file hook keeps it. 36 requests, under the
# compute limit of 120 a minute. The cost estimates start on Monday 28/12/2026 at 12:00
# Athens time; the ranking and the handover plans price a session that starts now, so a
# station's status, opening hours or drive time can differ between the two runs.
set -u
LABEL="${1:?usage: live.sh before|after}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/$LABEL"
mkdir -p "$OUT"
API=http://127.0.0.1:8740/api
MODELY=f971d26b-2207-45d1-869b-6721d0b38a9b   # Tesla Model Y Long Range AWD: the planner's default
B250E=94766af6-063d-4516-9775-2246a3a01d1d    # Mercedes B 250 e: AC only
START=2026-12-28T12:00:00+02:00
c() { curl -s --noproxy '*' "$@"; }
post() {  # name path body
  c -o "$OUT/$1.json" -w "  HTTP %{http_code}  %{time_total}s\n" \
    -H 'content-type: application/json' -X POST "$API$2" -d "$3"
  echo >>"$OUT/$1.json"
}
estimate_summary() {
  python3 - "$OUT/$1.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
if "net" not in b:
    print("  ", b)
    raise SystemExit
lines = ", ".join(f'{x["type"]} {x["amount"]}' for x in b["breakdown"])
print(f'  tariff {b["tariff_id"]}: net {b["net"]} | vat {b["vat"]} | total {b["total"]}'
      f' | vat_declared {b["vat_declared"]} | breakdown {lines}')
if b.get("multiple_tariffs"):
    print(f'  range_net {b["range_net"]} | range_total {b["range_total"]}')
    for a in b["alternatives"]:
        print(f'  alternative tariff {a["tariff_id"]}: net {a["net"]} | total {a["total"]}')
PY
}
options_summary() {
  python3 - "$OUT/$1.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
if "options" not in b:
    print("  ", b)
    raise SystemExit
print(f'  departure_at {b.get("departure_at", "-")} | considered {b["stations_considered"]}'
      f' | excluded {b["excluded"]}')
for o in b["options"]:
    s, k, ch, p = o["station"], o["connector"], o["charge"], o["price"]
    price = f'{p["low"]}-{p["high"]} {p["currency"]}' if p else "unknown"
    print(f'  #{o["rank"]} {s["name"]} ({s["city"]}) [{s["id"]}] | {k["socket"]} {k["kw"]} kW'
          f' {k["status"]} | drive {o["drive"]["minutes"]} min | charge {ch["minutes"]} min,'
          f' {ch["kwh_billed"]} kWh | price {price} | C {o["cost_eur"]} | opening {o["opening"]}')
e = b["explanation"]
print("  explanation:", None if e is None else e["text"])
PY
}
# connector tariff kwh minutes label
CONNECTORS=(
  "2796 8 10 60 Sentido Unique Blue, Heraklion (Fortisis, AC 22 kW)"
  "2768 8 10 60 Metropolitan Expo - Airport Athens, Spata (Fortisis, AC 22 kW)"
  "2779 10 10 60 Marina Rethymnou (Fortisis, AC 22 kW)"
  "2808 11 10 60 Cityzen Marousi KRONOS (Fortisis, AC 22 kW)"
  "2819 13 30 30 TZOURAMANIS BMW-MINI, Patra (Fortisis, DC 40 kW)"
  "8995 106 10 60 Cafe Halfman, Marousi (Joltie, AC 22 kW)"
  "8786 106 30 30 The Fixers, Agios Dimitrios (Joltie, DC 47 kW)"
  "4662 37 10 60 Polis Park Rizari (PlugQ, AC 22 kW): paid parking in a second element"
  "4672 38 30 30 Polis Park Rizari (PlugQ, DC 50 kW): paid parking in a second element"
  "1755 7 10 60 Shell 191 (ERMIS, AC 22 kW): TIME and PARKING_TIME at 0"
  "1753 6 30 30 Shell 206 (ERMIS, DC 180 kW): TIME and PARKING_TIME at 0"
  "7296 1 10 60 AIA Short Term 1 Parking (DEI Blue, AC 22 kW): energy only"
  "7304 2 30 30 AIA Short Term 1 Parking (DEI Blue, DC 160 kW): energy only"
  "7307 3 30 30 AIA Short Term 1 Parking (DEI Blue, DC 50 kW): two tariffs"
)
{
echo "# Decision 1 of Φ5, live checks ($LABEL), $(date -u +%FT%TZ), through Caddy :8740/api"
echo
echo "## 1. POST /v1/cost/estimate, start $START: the session alone, then with 20 minutes parked"
for row in "${CONNECTORS[@]}"; do
  read -r id tariff kwh minutes label <<<"$row"
  echo
  echo "### connector $id, tariff $tariff: $label; $kwh kWh in $minutes min"
  post "estimate-$id" /v1/cost/estimate \
    "{\"connector_id\":$id,\"kwh\":$kwh,\"minutes\":$minutes,\"start_at\":\"$START\"}"
  estimate_summary "estimate-$id"
  echo "  + parking_minutes 20"
  post "estimate-$id-park-20" /v1/cost/estimate \
    "{\"connector_id\":$id,\"kwh\":$kwh,\"minutes\":$minutes,\"start_at\":\"$START\",\"parking_minutes\":20}"
  estimate_summary "estimate-$id-park-20"
done
echo
echo "## 2. POST /v1/stations/rank, 20 -> 80 %, radius 10 km, limit 20 (the most it gives)"
for place in "marousi 38.0478 23.8045" "heraklion 35.3387 25.1442" "athens 37.9800 23.7300"; do
  read -r name lat lon <<<"$place"
  for car in "b250e $B250E" "modely $MODELY"; do
    read -r cname cid <<<"$car"
    echo
    echo "### $name ($lat, $lon), $cname"
    post "rank-$name-$cname" /v1/stations/rank \
      "{\"vehicle_id\":\"$cid\",\"lat\":$lat,\"lon\":$lon,\"soc_from\":20,\"soc_to\":80,\"radius_km\":10,\"limit\":20}"
    options_summary "rank-$name-$cname"
  done
done
echo
echo "## 3. POST /v1/handover/plan from ath-airport, 20 -> 80 %, limit 20"
for car in "modely $MODELY" "b250e $B250E"; do
  read -r cname cid <<<"$car"
  echo
  echo "### ath-airport, $cname"
  post "plan-ath-airport-$cname" /v1/handover/plan \
    "{\"vehicle_id\":\"$cid\",\"point\":\"ath-airport\",\"soc_from\":20,\"soc_to\":80,\"limit\":20}"
  options_summary "plan-ath-airport-$cname"
done
} | tee "$OUT/live.txt"
