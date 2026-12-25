#!/usr/bin/env bash
# Decision 2 of Φ5 (the N1 night rule, ADR 0031): what the dev API (uvicorn --reload on the
# working tree, dev database) serves through Caddy :8740/api after the change.
#
#   docs/evidence/f5-d2-night-stale/live.sh day|night
#
# First checks that ilektron-api-1 runs the new is_stale, then asks for the home page
# summary, every page of GET /v1/stations?status=available (100 a page, following
# next_cursor; the filter runs after paging, so pages come back short) and
# GET /v1/networks/blink. Writes <label>/live.txt, <label>/summary.json,
# <label>/networks-blink.json and <label>/available.json (what the pages held: station
# count, per brand, and how many of their EVSEs are AVAILABLE or masked), each with a final
# newline as the repo's end-of-file hook keeps it. About 50 requests, under the read limit
# of 300 a minute. Run snapshot.sh just before, so compare.py can check one against the other.
set -u
LABEL="${1:?usage: live.sh day|night}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/$LABEL"
mkdir -p "$OUT"
API=http://127.0.0.1:8740/api
c() { curl -s --noproxy '*' "$@"; }
{
echo "# Decision 2 of Φ5, live checks ($LABEL), $(date -u +%FT%TZ)" \
     "($(TZ=Europe/Athens date +'%d/%m %H:%M') Athens), through Caddy :8740/api"
echo
echo "## the code ilektron-api-1 runs"
docker exec -i ilektron-api-1 python - <<'PY'
import inspect
from datetime import UTC, datetime
import ilektron_common.staleness as s
src = inspect.getsource(s.is_stale)
print(f"  {s.__file__}")
print(f"  night rule present (last_window_end): {'last_window_end' in src}")
print(f"  is_stale(None, 25/12 23:30 Athens) = {s.is_stale(None, datetime(2026, 12, 25, 21, 30, tzinfo=UTC))}"
      " (the old rule said False)")
PY
echo
echo "## GET /v1/stations/summary"
c -o "$OUT/summary.json" -w "  HTTP %{http_code}  %{time_total}s\n" "$API/v1/stations/summary"
echo >>"$OUT/summary.json"
python3 - "$OUT/summary.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print(f'  total_stations {b["total_stations"]} | total_evses {b["total_evses"]}'
      f' | evses_by_effective_status {b["evses_by_effective_status"]}')
PY
echo
echo "## GET /v1/stations?status=available, every page"
CURSOR=""
PAGE=0
rm -f "$OUT"/.page-*.json
while :; do
  PAGE=$((PAGE + 1))
  URL="$API/v1/stations?status=available&limit=100${CURSOR:+&cursor=$CURSOR}"
  CODE=$(c -o "$OUT/.page-$PAGE.json" -w "%{http_code}" "$URL")
  if [ "$CODE" != 200 ]; then
    echo "  page $PAGE: HTTP $CODE"; cat "$OUT/.page-$PAGE.json"; echo; break
  fi
  CURSOR=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["next_cursor"] or "")' \
    "$OUT/.page-$PAGE.json")
  [ -z "$CURSOR" ] && break
done
python3 - "$OUT" "$PAGE" <<'PY'
import collections, json, os, sys
out, pages = sys.argv[1], int(sys.argv[2])
items, per_page = [], []
for p in range(1, pages + 1):
    path = os.path.join(out, f".page-{p}.json")
    page = json.load(open(path))
    per_page.append(len(page.get("items", [])))
    items += page.get("items", [])
    os.remove(path)
evses = [e for s in items for e in s["evses"]]
summary = {
    "pages": pages,
    "stations_per_page": per_page,
    "stations": len(items),
    "distinct_station_ids": len({s["id"] for s in items}),
    "stations_by_brand": dict(collections.Counter(s["brand"] or "-" for s in items).most_common()),
    "evses_on_these_stations": len(evses),
    "evses_effective_available": sum(e["effective_status"] == "AVAILABLE" for e in evses),
    "evses_stale": sum(e["stale"] for e in evses),
    "stations_with_a_stale_evse": sum(any(e["stale"] for e in s["evses"]) for s in items),
}
with open(os.path.join(out, "available.json"), "w") as f:
    json.dump(summary, f, indent=1, ensure_ascii=False)
    f.write("\n")
print(f'  {pages} pages, {summary["stations"]} stations ({summary["distinct_station_ids"]} distinct)'
      f' | AVAILABLE EVSEs on them {summary["evses_effective_available"]}'
      f' | stale EVSEs on them {summary["evses_stale"]}')
print(f'  BLINK stations listed: {summary["stations_by_brand"].get("BLINK", 0)}')
PY
echo
echo "## GET /v1/networks/blink"
c -o "$OUT/networks-blink.json" -w "  HTTP %{http_code}  %{time_total}s\n" "$API/v1/networks/blink"
echo >>"$OUT/networks-blink.json"
python3 - "$OUT/networks-blink.json" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print(f'  {b["display_name"]}: {b["station_count"]} stations, {b["evse_count"]} EVSEs'
      f' | evses_by_effective_status {b["evses_by_effective_status"]}')
PY
} 2>&1 | tee "$OUT/live.txt"
