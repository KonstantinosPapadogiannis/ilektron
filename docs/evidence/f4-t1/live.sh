#!/usr/bin/env bash
# Φ4-T1 live check through Caddy (:8740) on the dev API (uvicorn --reload), database
# migrated to 0006 and filled by the worker's import at startup.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
B=http://127.0.0.1:8740/api/v1
O=$(mktemp)
trap 'rm -f "$O"' EXIT

FLEET_TS="$ROOT/apps/web/src/lib/fleet.ts"
mapfile -t FLEET < <(sed -n '/export const FLEET = \[/,/\]/p' "$FLEET_TS" | grep -o '"[0-9a-f-]\{36\}"' | tr -d '"')
DEFAULT=$(grep -o 'DEFAULT_VEHICLE = "[0-9a-f-]*"' "$FLEET_TS" | grep -o '[0-9a-f-]\{36\}')
COMPARE_2=$(grep -o 'COMPARE = \[DEFAULT_VEHICLE, "[0-9a-f-]*"' "$FLEET_TS" | grep -o '[0-9a-f-]\{36\}')

echo "## 1. the web's fleet: every FLEET id in one request, one ids= per model"
args=()
for id in "${FLEET[@]}"; do args+=(--data-urlencode "ids=$id"); done
code=$(curl -s --compressed -o "$O" -w '%{http_code} %{time_total}s' -G "$B/vehicles" "${args[@]}")
echo "  $code, ${#FLEET[@]} ids asked (fleet.ts)"
python3 - "$O" "$DEFAULT" "$COMPARE_2" "${FLEET[@]}" <<'PY'
import json, sys
body = json.load(open(sys.argv[1]))
default, compare_2, fleet = sys.argv[2], sys.argv[3], sys.argv[4:]
ids = [v["id"] for v in body["items"]]
print(f"  items: {len(ids)}, missing: {body['missing']}")
print(f"  same order as asked: {ids == fleet}")
print(f"  DEFAULT_VEHICLE {default} present: {default in ids}")
print(f"  COMPARE[1] {compare_2} present: {compare_2 in ids}")
for v in body["items"]:
    name = " ".join(x for x in (v["brand"], v["model"], v["variant"]) if x)
    curve = "no curve" if v["dc_curve"] is None else (
        f"{len(v['dc_curve'])}-point curve" + (" (default)" if v["dc_curve_is_default"] else ""))
    print(f"    {name:<44} {v['usable_kwh']:>5} kWh {v['consumption_kwh_100km']:>4} kWh/100km"
          f"  DC {v['dc_max_kw']}  {curve}")
PY
echo
echo "## 2. ids joined by commas are refused (the old client sent them so)"
curl -s -o "$O" -w '  %{http_code} %{content_type}\n' -G "$B/vehicles" --data-urlencode "ids=${FLEET[0]},${FLEET[1]}"
python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print("  code:", b["code"])' "$O"
echo
echo "## 3. search by name, however it is typed"
for q in id3 "ID.3" "τέσλα" "urban cruiser" "dolphin surf" "inster" "frontera"; do
  code=$(curl -s --compressed -o "$O" -w '%{http_code} %{time_total}s' -G "$B/vehicles" \
    --data-urlencode "query=$q" --data-urlencode "limit=5")
  printf '  query=%-14s %s  ' "$q" "$code"
  python3 -c '
import json, sys
items = json.load(open(sys.argv[1]))["items"]
print(len(items), "items")
for v in items:
    print("      ", v["id"], "|", v["brand"], v["model"], v["variant"] or "", "|", v["source"])
' "$O"
done
echo
echo "## 4. one vehicle: a catalogue row, an extra row, an unknown id, a bad id"
EXTRA=47660937-87b2-4a3e-bd25-535e454222b9
for id in "$DEFAULT" "$EXTRA"; do
  curl -s --compressed -o "$O" -w "  /vehicles/$id %{http_code}\n" "$B/vehicles/$id"
  python3 -c '
import json, sys
v = json.load(open(sys.argv[1]))
print("    ", v["brand"], v["model"], v["variant"], "| source:", v["source"], "|", v["source_url"])
' "$O"
done
curl -s -o "$O" -w '  /vehicles/00000000-0000-4000-8000-0000000000ff %{http_code} %{content_type}\n' \
  "$B/vehicles/00000000-0000-4000-8000-0000000000ff"
python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print("    code:", b["code"], "| instance:", b["instance"])' "$O"
curl -s -o "$O" -w '  /vehicles/not-a-uuid %{http_code}\n' "$B/vehicles/not-a-uuid"
python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print("    code:", b["code"])' "$O"
echo
echo "## 5. /sources names Open EV Data with its licence"
curl -s --compressed "$B/sources" | python3 -c '
import json, sys
for s in json.load(sys.stdin)["items"]:
    print("  -", json.dumps(s, ensure_ascii=False))
'
echo
echo "## 6. the OpenAPI document served through Caddy, against the committed one"
curl -s "$B/openapi.json" > "$O"
python3 - "$O" "$ROOT/apps/web/src/lib/api/openapi.json" <<'PY'
import json, sys
served, committed = (json.load(open(p)) for p in sys.argv[1:])
# FastAPI adds `servers` from the app's root_path when it serves the document.
servers = served.pop("servers", None)
committed.pop("servers", None)
print(f"  servers={json.dumps(servers)}; identical apart from servers: {served == committed}")
for p, v in served["paths"].items():
    if p.startswith("/v1/vehicles"):
        for m in v:
            print(f"    {m.upper():<5} /api{p}")
PY
echo
echo "## 7. time per request (median of 15, through Caddy)"
t() {
  for _ in $(seq 15); do curl -s -o /dev/null -w '%{time_total}\n' -G "$@"; done | sort -n | sed -n 8p
}
echo "  23 ids:         $(t "$B/vehicles" "${args[@]}") s"
echo "  query=id3:      $(t "$B/vehicles" --data-urlencode query=id3) s"
echo "  query=τέσλα:    $(t "$B/vehicles" --data-urlencode query=τέσλα) s"
echo "  /vehicles/{id}: $(t "$B/vehicles/$DEFAULT") s"
