#!/usr/bin/env bash
# What the live API says about the four hand-checked stations (ADR 0033), saved as
# <label>.json: each one's page and search result, the handover points' counts at 15 km,
# and a plan from Heraklion airport at 15 km, the radius the wrong Kokkonis pin falls in.
# Usage: live.sh before|after   (from the repo root, with the dev stack up)
set -euo pipefail
label=${1:?before or after}
base=${ILEKTRON_API:-http://127.0.0.1:8740/api/v1}
out=docs/evidence/f5-d3-position-doubts/$label.json
car=d8044adf-2538-4d45-b2d8-2b2fd0951766 # Volkswagen ID.3 58 kWh, type2 and ccs
kokkonis=GR-BLK-Sa6bc8a43-cf2a-49cc-8b79-445bd25068cd

ids=("$kokkonis" GR-PPC-Scs40832-L GR-PPC-Scs42080-L GR-PPC-Scs32731-L)
names=("Kokkonis Mercedes Benz" "VW Kapageridis" "ROLOI CAFEE" "G065 AB Melissia")

stations='[]'
for i in "${!ids[@]}"; do
  id=${ids[$i]}
  page=$(curl -sf "$base/stations/$id" | jq '{id, name, address, city, lat, lon, doubt}')
  found=$(curl -sfG "$base/search" --data-urlencode "q=${names[$i]}" \
    | jq --arg id "$id" '[.items[] | select(.id == $id) | .doubt] | if length == 0 then "not found" else .[0] end')
  stations=$(jq --argjson page "$page" --argjson found "$found" '. + [$page + {search_doubt: $found}]' <<<"$stations")
done

points=$(curl -sf "$base/handover/points?radius_km=15" \
  | jq '[.[] | {id, stations, dc_stations, dc_50kw_plus}]')

plan=$(curl -sf "$base/handover/plan" -H 'content-type: application/json' \
  -d "{\"vehicle_id\": \"$car\", \"point\": \"her-airport\", \"radius_km\": 15, \"soc_from\": 20, \"soc_to\": 80}" \
  | jq --arg k "$kokkonis" '{stations_considered, excluded,
      options: [.options[] | {rank, id: .station.id, name: .station.name, doubt: .station.doubt}],
      kokkonis_offered: ([.options[] | select(.station.id == $k)] | length > 0)}')

jq -n --arg at "$(date -u +%FT%TZ)" --argjson stations "$stations" --argjson points "$points" \
  --argjson plan "$plan" '{at: $at, stations: $stations, handover_points_15km: $points,
    plan_her_airport_15km: $plan}' >"$out"
echo "wrote $out"
