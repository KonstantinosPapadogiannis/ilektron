#!/usr/bin/env bash
# Φ3 close: live check through Caddy (:8740) on the dev stack, one section per point of
# the plan's Φ3. §7 sends 4 enquiries and the limit is 5 per client per clock hour, so a
# second run in the same hour gets 429 from its second POST there. §5 waits for the next
# minute, so its 121 requests start from an empty compute window (§2 sends one of its own).
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
B=http://127.0.0.1:8740/api/v1
H=$(mktemp) O=$(mktemp)
trap 'rm -f "$H" "$O"' EXIT

# Status, the problem body's code and instance if any, then the named response headers
# (lower-cased).
show() {
  local name=$1; shift
  curl -s -D "$H" -o "$O" "$@"
  local status headers code
  status=$(head -1 "$H" | cut -d' ' -f2)
  headers=$(grep -iE '^(content-type|etag|cache-control|retry-after|age|access-control-[a-z-]+|allow):' "$H" \
    | tr -d '\r' | sed -E 's/^([^:]+):/\L\1:/' | paste -sd'|' | sed 's/|/ | /g')
  code=$(python3 -c 'import json,sys
try:
    d = json.load(sys.stdin)
    print("code=%s  instance=%s  " % (d["code"], d.get("instance")) if "code" in d else "")
except Exception:
    print("")' < "$O" 2>/dev/null)
  printf '  %-34s %s  %s%s\n' "$name" "$status" "$code" "$headers"
}
etag() { grep -i '^etag:' "$H" | tr -d '\r' | cut -d' ' -f2-; }

echo "## 1. endpoints: the OpenAPI document served through Caddy, against the committed one"
curl -s "$B/openapi.json" > "$O"
python3 - "$O" "$ROOT/apps/web/src/lib/api/openapi.json" <<'PY'
import json, sys
served, committed = (json.load(open(p)) for p in sys.argv[1:])
# FastAPI adds `servers` from the app's root_path when it serves the document.
servers = served.pop("servers", None)
committed.pop("servers", None)
ops = [(m.upper(), p) for p, v in served["paths"].items() for m in v]
print(f"  served: {len(served['paths'])} paths, {len(ops)} operations, servers={json.dumps(servers)}")
print(f"  identical to the committed file apart from servers: {served == committed}")
for m, p in ops:
    print(f"    {m:<5} /api{p}")
PY
show "GET /api/meta (no version)" "http://127.0.0.1:8740/api/meta"
echo

echo "## 2. problem+json with a stable code"
show "GET /v1/stations/GR-NOPE-0" "$B/stations/GR-NOPE-0"
show "GET /v1/networks/no-such-network" "$B/networks/no-such-network"
show "GET /v1/stations?cursor=garbage" "$B/stations?cursor=garbage"
show "GET /v1/stations/geo?bbox=1,2,3" "$B/stations/geo?bbox=1,2,3"
show "GET /v1/status (no ids)" "$B/status"
show "GET /v1/search?q= (empty)" "$B/search?q="
show "POST /v1/cost/estimate {}" -X POST -H 'Content-Type: application/json' -d '{}' "$B/cost/estimate"
show "GET /v1/no-such-route" "$B/no-such-route"
echo

echo "## 3. ETag, If-None-Match and 304 (Caddy adds -zstd/-gzip to a compressed ETag)"
for enc in identity gzip zstd; do
  show "GET /v1/stations/geo [$enc]" -H "Accept-Encoding: $enc" "$B/stations/geo"
  bytes=$(stat -c %s "$O"); tag=$(etag)
  show "  again, If-None-Match $tag" -H "Accept-Encoding: $enc" -H "If-None-Match: $tag" "$B/stations/geo"
  echo "    body of the 200: $bytes bytes ($enc)"
done
# A browser keeps the ETag of the 304 (RFC 9111 §4.3.4), the backend's without the suffix,
# and sends that one next time.
tag=$(etag)
show "  then If-None-Match $tag [zstd]" -H 'Accept-Encoding: zstd' -H "If-None-Match: $tag" "$B/stations/geo"
curl -s "$B/stations?limit=3" | python3 -c 'import json,sys; print("\n".join(i["id"] for i in json.load(sys.stdin)["items"]))' > "$O.ids"
IDS=$(sed 's/^/ids=/' "$O.ids" | paste -sd'&'); rm -f "$O.ids"
show "GET /v1/status?$IDS" -H 'Accept-Encoding: zstd' "$B/status?$IDS"
tag=$(etag)
show "  again, If-None-Match $tag" -H 'Accept-Encoding: zstd' -H "If-None-Match: $tag" "$B/status?$IDS"
echo "  Cache-Control on the other reads:"
for p in stations/summary "stations?limit=1" networks meta sync/status sources; do show "GET /v1/$p" "$B/$p"; done
echo

echo "## 4. cursor pagination: three pages of five, disjoint (a cursor that does not decode is in §2)"
python3 - "$B" <<'PY'
import base64, json, sys, urllib.request
base, cursor, seen = sys.argv[1], None, []
for page in range(1, 4):
    url = f"{base}/stations?limit=5" + (f"&cursor={cursor}" if cursor else "")
    body = json.load(urllib.request.urlopen(url))
    ids = [i["id"] for i in body["items"]]
    seen += ids
    print(f"  page {page}: {', '.join(ids)}")
    cursor = body["next_cursor"]
    decoded = base64.urlsafe_b64decode(cursor).decode().replace("\x00", " | ")
    print(f"    next_cursor decodes to: {decoded}")
print(f"  {len(seen)} ids, {len(set(seen))} distinct")
PY
echo

echo "## 5. rate limits: 121 POSTs to /v1/cost/estimate (compute, 120 a minute) in one window"
python3 -c 'import time; time.sleep(60.5 - time.time() % 60)'
for _ in $(seq 121); do
  curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Content-Type: application/json' -d '{}' "$B/cost/estimate"
done | sort | uniq -c | sed 's/^/  /'
show "the 122nd" -X POST -H 'Content-Type: application/json' -d '{}' "$B/cost/estimate"
python3 -c 'import json,sys; d=json.load(sys.stdin); print("   ", json.dumps(d, ensure_ascii=False))' < "$O"
show "a GET meanwhile (read, 300 a minute)" "$B/meta"
echo

echo "## 6. search: accents, case and Greeklish give the same stations"
for q in Μυτιλήνη μυτιληνη ΜΥΤΙΛΗΝΗ Mytilini MYTILINI Mytilene; do
  curl -s -G "$B/search" --data-urlencode "q=$q" --data-urlencode limit=25 \
    | python3 -c 'import json,sys; print("\n".join(i["id"] for i in json.load(sys.stdin)["items"]))' > "$O.$q"
  printf '  q=%-10s %2s items, first: %s\n' "$q" "$(wc -l < "$O.$q")" "$(head -1 "$O.$q")"
done
python3 - "$O" <<'PY'
import sys
qs = ["Μυτιλήνη", "μυτιληνη", "ΜΥΤΙΛΗΝΗ", "Mytilini", "MYTILINI", "Mytilene"]
lists = [open(f"{sys.argv[1]}.{q}").read().split() for q in qs]
print(f"  the same list, in the same order, for all six: {all(l == lists[0] for l in lists)}")
PY
for q in Μυτιλήνη μυτιληνη ΜΥΤΙΛΗΝΗ Mytilini MYTILINI Mytilene; do rm -f "$O.$q"; done
echo

echo "## 7. enquiries: token, consent, too fast, honeypot, replay"
count() { docker exec ilektron-db-1 psql -U ilektron -d ilektron -tAc 'SELECT count(*) FROM contact_messages'; }
before=$(count)
show "GET /v1/enquiries/token" "$B/enquiries/token"
TOKEN=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' < "$O")
body() {
  python3 -c 'import json,sys; print(json.dumps({"name": "Live check", "email": "check@example.org",
    "locale": "el", "consent": sys.argv[1] == "1", "consent_version": "2026-12-23",
    "form_token": sys.argv[2], "website": sys.argv[3]}))' "$@"
}
show "POST, consent unticked" -X POST -H 'Content-Type: application/json' -d "$(body 0 "$TOKEN" '')" "$B/enquiries"
show "POST at once, token < 3 s old" -X POST -H 'Content-Type: application/json' -d "$(body 1 "$TOKEN" '')" "$B/enquiries"
python3 -c 'import time; time.sleep(4)'
show "POST after 4 s, honeypot filled" -X POST -H 'Content-Type: application/json' -d "$(body 1 "$TOKEN" 'https://spam.example')" "$B/enquiries"
show "POST the same token again" -X POST -H 'Content-Type: application/json' -d "$(body 1 "$TOKEN" '')" "$B/enquiries"
python3 -c 'import json,sys; print("   ", json.load(sys.stdin)["detail"])' < "$O"
echo "  contact_messages rows: $before before, $(count) after"
echo

echo "## 8. CORS: no middleware, so no Access-Control-* header for any origin"
show "GET /v1/meta, Origin example.org" -H 'Origin: https://example.org' "$B/meta"
show "OPTIONS preflight, Origin example.org" -X OPTIONS -H 'Origin: https://example.org' \
  -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: content-type' "$B/cost/estimate"
show "GET /v1/meta, our own origin" -H 'Origin: http://127.0.0.1:8740' "$B/meta"
echo

echo "## 9. carried to Φ4: the station list takes no bbox or near yet, and ignores both"
ids() { curl -s "$@" | python3 -c 'import json,sys; print(" ".join(i["id"] for i in json.load(sys.stdin)["items"]))'; }
ATHENS=23.69,37.94,23.78,38.02
printf '  %-44s %s\n' "GET /v1/stations?limit=3" "$(ids "$B/stations?limit=3")"
printf '  %-44s %s\n' "GET /v1/stations?limit=3&bbox=$ATHENS" "$(ids "$B/stations?limit=3&bbox=$ATHENS")"
printf '  %-44s %s\n' "GET /v1/stations?limit=3&near=37.98,23.73" "$(ids "$B/stations?limit=3&near=37.98,23.73")"
curl -s "$B/stations/geo" > "$O"
all=$(python3 -c 'import json,sys; print(len(json.load(sys.stdin)["features"]))' < "$O")
curl -s "$B/stations/geo?bbox=$ATHENS" > "$O"
boxed=$(python3 -c 'import json,sys; print(len(json.load(sys.stdin)["features"]))' < "$O")
echo "  the map feed does take one: GET /v1/stations/geo?bbox=$ATHENS has $boxed of $all features"
