#!/usr/bin/env bash
# Φ4-T2 live check through Caddy (:8740) on the dev API (uvicorn --reload), database
# migrated to 0008 and the handover points written by the worker at startup; OSRM on :8714
# (make routing).
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
B=http://127.0.0.1:8740/api/v1
OSRM=http://127.0.0.1:8714
COMPOSE=(docker compose -f "$ROOT/infra/compose.yaml")
O=$(mktemp)
H=$(mktemp)
trap 'rm -f "$O" "$H"' EXIT
uncache() { "${COMPOSE[@]}" exec -T redis redis-cli DEL "cache:handover:points:$1" >/dev/null; }

echo "## 1. the board as the web asks for it: radius_km=10 (BOARD_RADIUS_KM), cache emptied first"
uncache 10
code=$(curl -s --compressed -D "$H" -o "$O" -w '%{http_code} %{content_type} %{time_total}s' "$B/handover/points?radius_km=10")
echo "  $code; Age header: $(grep -i '^age:' "$H" | tr -d '\r' || true)"
cp "$O" "$O.first"
python3 - "$O" <<'PY'
import json, sys
points = json.load(open(sys.argv[1]))
print(f"  {len(points)} points, keys: {', '.join(points[0])}")
print(f"  {'id':<13} {'kind':<8} {'lat':>9} {'lon':>9} {'stations':>8} {'dc':>4} {'dc50+':>5}  name | name_en | source")
for p in points:
    print(f"  {p['id']:<13} {p['kind']:<8} {p['lat']:>9} {p['lon']:>9} {p['stations']:>8} {p['dc_stations']:>4}"
          f" {p['dc_50kw_plus']:>5}  {p['name']} | {p['name_en']} | {p['source']}")
PY
echo
echo "## 2. the same request again: from the cache, with its Age, same body"
sleep 2
code=$(curl -s --compressed -D "$H" -o "$O" -w '%{http_code}' "$B/handover/points?radius_km=10")
echo "  $code; Age header: $(grep -i '^age:' "$H" | tr -d '\r'); same body: $(cmp -s "$O" "$O.first" && echo yes || echo no)"
rm -f "$O.first"
echo
echo "## 3. one point, against its row in the list, at the board's and the planner's radii"
for km in 10 15 40; do
  uncache "$km"
  curl -s --compressed -o "$O" "$B/handover/points?radius_km=$km"
  curl -s --compressed -o "$O.one" -w "  /handover/points/ath-airport?radius_km=$km %{http_code}" \
    "$B/handover/points/ath-airport?radius_km=$km"
  python3 - "$O" "$O.one" <<'PY'
import json, sys
row = next(p for p in json.load(open(sys.argv[1])) if p["id"] == "ath-airport")
one = json.load(open(sys.argv[2]))
print(f"; equals the list's row: {one == row}; stations {one['stations']}, DC {one['dc_stations']},"
      f" DC 50 kW+ {one['dc_50kw_plus']}")
PY
done
rm -f "$O.one"
echo
echo "## 4. refusals"
curl -s -o "$O" -w '  /handover/points/kos-airport %{http_code} %{content_type}\n' "$B/handover/points/kos-airport"
python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print("    code:", b["code"], "| title:", b["title"], "| instance:", b["instance"])' "$O"
for path in "points/ATH" "points/ath_airport" "points?radius_km=0" "points?radius_km=51" "points?radius_km=2.5"; do
  curl -s -o "$O" -w "  /handover/$path %{http_code} " "$B/handover/$path"
  python3 -c 'import json,sys; print("code:", json.load(open(sys.argv[1]))["code"])' "$O"
done
echo
echo "## 5. the OpenAPI document served through Caddy, against the committed one"
curl -s "$B/openapi.json" > "$O"
python3 - "$O" "$ROOT/apps/web/src/lib/api/openapi.json" <<'PY'
import json, sys
served, committed = (json.load(open(p)) for p in sys.argv[1:])
# FastAPI adds `servers` from the app's root_path when it serves the document.
servers = served.pop("servers", None)
committed.pop("servers", None)
print(f"  servers={json.dumps(servers)}; identical apart from servers: {served == committed}")
for p, v in served["paths"].items():
    if p.startswith("/v1/handover"):
        for m in v:
            print(f"    {m.upper():<5} /api{p}")
PY
echo
echo "## 6. OSRM (make routing): a route and a table between handover points, from the API's positions"
"${COMPOSE[@]}" ps osrm --format '  {{.Name}} {{.Status}} {{.Ports}}'
curl -s --compressed "$B/handover/points" > "$O"
python3 - "$O" "$OSRM" <<'PY'
import json, sys, urllib.request
points = {p["id"]: p for p in json.load(open(sys.argv[1]))}
osrm = sys.argv[2]
def at(slug):
    return f"{points[slug]['lon']},{points[slug]['lat']}"
url = f"{osrm}/route/v1/driving/{at('syntagma')};{at('ath-airport')}?overview=false"
route = json.load(urllib.request.urlopen(url))
r = route["routes"][0]
print(f"  route syntagma -> ath-airport: {route['code']}, {r['distance'] / 1000:.1f} km, {r['duration'] / 60:.1f} min")
attica = ["ath-airport", "piraeus-port", "rafina-port", "larissis", "syntagma", "glyfada"]
url = f"{osrm}/table/v1/driving/{';'.join(at(s) for s in attica)}?annotations=duration,distance"
table = json.load(urllib.request.urlopen(url))
print(f"  table of the {len(attica)} Attica points: {table['code']}; minutes, row = from:")
print("  " + " " * 13 + "".join(f"{s[:8]:>9}" for s in attica))
for s, row in zip(attica, table["durations"]):
    print(f"  {s:<13}" + "".join(f"{d / 60:>9.1f}" for d in row))
snap = max(w["distance"] for w in table["sources"])
print(f"  farthest snap from a point to the road graph: {snap:.0f} m")
PY
echo
echo "## 7. time per request (median of 15, through Caddy)"
t() {
  for _ in $(seq 15); do curl -s -o /dev/null -w '%{time_total}\n' "$@"; done | sort -n | sed -n 8p
}
tcold() {
  for _ in $(seq 15); do uncache 10; curl -s -o /dev/null -w '%{time_total}\n' "$@"; done | sort -n | sed -n 8p
}
echo "  /handover/points, computed:   $(tcold "$B/handover/points?radius_km=10") s"
echo "  /handover/points, cached:     $(t "$B/handover/points?radius_km=10") s"
echo "  /handover/points/ath-airport: $(t "$B/handover/points/ath-airport") s"
