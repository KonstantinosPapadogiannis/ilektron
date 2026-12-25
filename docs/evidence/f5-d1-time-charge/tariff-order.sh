#!/usr/bin/env bash
# Decision 1 of Φ5, a side finding of live.sh: the dynamic feed lists a connector's tariffs
# in an order that changes from one sync to the next, the collector stores that order as
# connector_tariffs.position, and POST /v1/cost/estimate returns the tariff at position 0
# as its net and total. Saves the order of every connector's tariffs, waits for the next
# dynamic sync that applies changes (at most 15 minutes), saves it again and counts.
#
#   docs/evidence/f5-d1-time-charge/tariff-order.sh | tee docs/evidence/f5-d1-time-charge/tariff-order.txt
set -euo pipefail
q() { docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At -v ON_ERROR_STOP=1 "$@"; }
links() { q -F',' -c "SELECT connector_id, position, tariff_id FROM connector_tariffs ORDER BY 1, 2" > "$1"; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

last=$(q -c "SELECT coalesce(max(id), 0) FROM sync_runs WHERE feed = 'dynamic'")
links "$TMP/1.csv"
t1=$(date -u +%FT%TZ)
run=""
for _ in $(seq 1 180); do
  run=$(q -F' ' -c "SELECT id, to_char(started_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'),
                           counts ->> 'tariff_links_removed', counts ->> 'tariff_links'
                    FROM sync_runs
                    WHERE feed = 'dynamic' AND outcome = 'ok' AND id > $last
                    ORDER BY id LIMIT 1")
  [ -n "$run" ] && break
  sleep 5
done
[ -n "$run" ] || { echo "no dynamic sync with changes within 15 minutes"; exit 1; }
links "$TMP/2.csv"
t2=$(date -u +%FT%TZ)

python3 - "$TMP/1.csv" "$TMP/2.csv" "$t1" "$t2" "$run" <<'PY'
import collections
import sys

def load(path):
    rows = collections.defaultdict(list)
    for line in open(path):
        connector, position, tariff = map(int, line.strip().split(","))
        rows[connector].append((position, tariff))
    return {c: [t for _, t in sorted(v)] for c, v in rows.items()}

first, second = load(sys.argv[1]), load(sys.argv[2])
run_id, run_at, removed, links = sys.argv[5].split()
both = [c for c in first if c in second]
multi = [c for c in both if len(first[c]) > 1]
same = [c for c in multi if sorted(first[c]) == sorted(second[c])]
moved = [c for c in same if first[c] != second[c]]
new_first = [c for c in same if first[c][0] != second[c][0]]
single = [c for c in both if len(first[c]) == 1 and first[c] != second[c]]
print("# Decision 1 of Φ5, side finding: the order of a connector's tariffs between two syncs")
print()
print(f"order saved at {sys.argv[3]}, then after dynamic sync {run_id} (started {run_at}),"
      f" which rewrote {removed} of {links} tariff links; saved again at {sys.argv[4]}")
print(f"connectors in both: {len(both)}; with two or more tariffs: {len(multi)}, all different"
      f" tariffs: {sum(len(set(first[c])) == len(first[c]) for c in multi)}")
print(f"  the same tariffs after the sync: {len(same)}")
print(f"  in another order: {len(moved)}")
print(f"  with another tariff first, the one POST /v1/cost/estimate returns as net and total:"
      f" {len(new_first)}")
print(f"connectors with one tariff that changed tariff: {len(single)}")
for c in new_first[:5]:
    print(f"  connector {c}: tariffs {first[c]} -> {second[c]}")
PY
