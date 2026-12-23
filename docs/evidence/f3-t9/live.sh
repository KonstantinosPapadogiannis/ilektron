#!/usr/bin/env bash
# Φ3-T9 live check through Caddy (:8740) on the dev API (uvicorn --reload, new router),
# database migrated to 0005.
B=http://127.0.0.1:8740/api/v1
OUT=$(mktemp)
probe() {
  curl -s --compressed -o "$OUT" -w '%{http_code} %{time_total}s' -G "$B/search" \
    --data-urlencode "q=$1" --data-urlencode "limit=${2:-5}"
  printf '  q=%-12s %s\n' "$1" "$(python3 -c '
import json, sys
items = json.load(sys.stdin)["items"]
print(len(items), "items")
for i in items:
    print("      ", i["id"], "|", i["name"], "|", i["city"])
' < "$OUT")"
}
echo "## the city, typed in Greek and in English: the same first five"
for q in Ηράκλειο Heraklion Herakleion; do probe "$q"; done
for q in Αθήνα Athens; do probe "$q"; done
echo
echo "## the start of an English word and a typo"
for q in athe Heraclion Corf; do probe "$q" 3; done
echo
echo "## a station whose city the feed wrote in English, found by the Greek name"
probe "Κέρκυρα" 100 >/dev/null
python3 -c '
import json, sys
items = json.load(sys.stdin)["items"]
en = [i for i in items if i["city"].strip().lower() == "corfu"]
print("  q=Κέρκυρα:", len(items), "items,", len(en), "with city Corfu, e.g.", en[0]["id"], "|", en[0]["name"])
' < "$OUT"
echo
echo "## time per request (median of 15, through Caddy)"
for q in Ηράκλειο Heraklion Αθήνα Athens Μυτιλήνη lidl; do
  times=$(for _ in $(seq 15); do
    curl -s -o /dev/null -w '%{time_total}\n' -G "$B/search" --data-urlencode "q=$q" --data-urlencode limit=25
  done | sort -n | sed -n 8p)
  printf '  q=%-12s %s s\n' "$q" "$times"
done
rm -f "$OUT"
