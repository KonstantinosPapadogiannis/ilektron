#!/usr/bin/env bash
# Φ3-T6 live check through Caddy (:8740).
T=$(mktemp -d)
B=http://127.0.0.1:8740/api/v1
IDS='ids=GR-2E4-S0eb5b75743-L&ids=GR-HEC-SR010%20t&ids=GR-EMU-S2187142528830296584912912-L&ids=GR-NOPE-1&ids=GR-2E4-S0eb5b75743-L'
echo "## 1. /status: a real id, one with a space, a hidden one, an unknown one, a repeat"
echo "\$ curl -s --compressed '$B/status?$IDS'"
curl -s --compressed "$B/status?$IDS" -o $T/s.body -D $T/s.head >/dev/null
grep -iE '^(HTTP|etag|cache-control|content-encoding|content-type|x-ratelimit)' $T/s.head
python3 -m json.tool $T/s.body
ET=$(grep -i '^etag' $T/s.head | cut -d' ' -f2 | tr -d '\r')
echo
echo "## 2. the same request with If-None-Match: $ET -> 304, empty body"
curl -si --compressed -H "If-None-Match: $ET" "$B/status?$IDS" | grep -iE '^(HTTP|etag|cache-control|content-length)'
echo "body bytes: $(curl -s --compressed -H "If-None-Match: $ET" "$B/status?$IDS" | wc -c)"
echo
echo "## 3. If-None-Match with another tag -> 200"
curl -s -o /dev/null -w '%{http_code}\n' --compressed -H 'If-None-Match: "other"' "$B/status?$IDS"
echo
echo "## 4. no ids -> 422 problem+json"
curl -si "$B/status" | grep -iE '^(HTTP|content-type)'; curl -s "$B/status"; echo
echo
echo "## 5. 100 ids -> 200, 101 ids -> 422"
Q100=$(python3 -c "print('&'.join(f'ids=GR-X-{i}' for i in range(100)))")
Q101=$(python3 -c "print('&'.join(f'ids=GR-X-{i}' for i in range(101)))")
curl -s -o /dev/null -w '100: %{http_code}\n' "$B/status?$Q100"
curl -s -o /dev/null -w '101: %{http_code}\n' "$B/status?$Q101"
curl -s "$B/status?$Q101" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['code'], d['status'])"
echo
for slug in dei-blue blink; do
  echo "## 6. /networks/$slug"
  curl -si --compressed "$B/networks/$slug" | grep -iE '^(HTTP|content-type)'
  curl -s --compressed "$B/networks/$slug" | python3 -m json.tool
  echo
done
echo "## 7. station_count matches the /networks list"
curl -s "$B/networks" | python3 -c "import json,sys; d=json.load(sys.stdin); items=d['items'] if isinstance(d,dict) else d; print({i['slug']: i['station_count'] for i in items if i['slug'] in ('dei-blue','blink')})"
echo
echo "## 8. unknown slug -> 404 problem+json"
curl -si "$B/networks/no-such-network" | grep -iE '^(HTTP|content-type)'; curl -s "$B/networks/no-such-network"; echo
