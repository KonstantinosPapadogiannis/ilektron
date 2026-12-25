#!/usr/bin/env bash
# Decision 2 of Φ5 (the N1 night rule, ADR 0031): freeze what the stale rule sees, so the
# rule before and after the change runs on the same input.
#
# Two parts, both over visible EVSEs (location publish, not test, not removed; EVSE not
# removed), counted per operator and status, with the stations behind each count:
#
# - "now": the live tables as they are at snapshot time, with each operator's
#   last_change_at and checked_at from operator_heartbeats. Taken by day this only shows
#   that the day rule did not change; taken after 23:00 it is the real-night check.
# - "instants": the same counts at past instants, rebuilt from status_events. An EVSE's
#   status at T is the previous_status of its first event after T, or its status now if
#   none came after T. An operator's last_change_at at T is what the worker wrote at its
#   last sync up to T that had a transition for that operator: max(source_last_updated) of
#   that sync's transitions (swap.py, coalesce keeps the old value otherwise). A location
#   or EVSE counts at T if it was first seen by T and not removed by T. The rebuild is also
#   run at snapshot time, and its last_change_at is compared with operator_heartbeats.
#
# Every instant is a whole minute, Europe/Athens. Writes snapshot.json next to this script.
set -euo pipefail
OUT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At -v ON_ERROR_STOP=1 \
  > "$OUT/snapshot.raw.json" <<'SQL'
WITH instants(label, t) AS (
  VALUES
    -- the night of 23 to 24/12, the first one the collector covers from end to end
    ('2026-12-23 22:59', timestamptz '2026-12-23 22:59 Europe/Athens'),
    ('2026-12-23 23:00', timestamptz '2026-12-23 23:00 Europe/Athens'),
    ('2026-12-23 23:30', timestamptz '2026-12-23 23:30 Europe/Athens'),
    ('2026-12-24 02:30', timestamptz '2026-12-24 02:30 Europe/Athens'),
    ('2026-12-24 06:59', timestamptz '2026-12-24 06:59 Europe/Athens'),
    ('2026-12-24 07:00', timestamptz '2026-12-24 07:00 Europe/Athens'),
    -- the night of 24 to 25/12, up to 04:27 when the collector stopped until 09:56
    ('2026-12-24 22:59', timestamptz '2026-12-24 22:59 Europe/Athens'),
    ('2026-12-24 23:00', timestamptz '2026-12-24 23:00 Europe/Athens'),
    ('2026-12-24 23:30', timestamptz '2026-12-24 23:30 Europe/Athens'),
    ('2026-12-25 02:30', timestamptz '2026-12-25 02:30 Europe/Athens'),
    ('2026-12-25 02:36', timestamptz '2026-12-25 02:36 Europe/Athens'),
    -- the rebuild at snapshot time, to check it against operator_heartbeats
    ('now', date_trunc('minute', now()))
),
op AS (
  SELECT o.id, coalesce(o.name_raw, o.country_code || '-' || o.party_id) AS name,
         o.country_code || '-' || o.party_id AS party
  FROM operators o
),
-- the live tables, as the API reads them
now_evse AS (
  SELECT l.operator_id, e.status, e.location_id
  FROM evses e
  JOIN locations l ON l.id = e.location_id
   AND l.publish AND NOT l.is_test AND l.removed_at IS NULL
  WHERE e.removed_at IS NULL
),
now_counts AS (
  SELECT operator_id,
         jsonb_object_agg(status, n ORDER BY status) AS evses,
         jsonb_object_agg(status, s ORDER BY status) AS stations
  FROM (
    SELECT operator_id, status, count(*) AS n, count(DISTINCT location_id) AS s
    FROM now_evse GROUP BY 1, 2
  ) g
  GROUP BY operator_id
),
-- the rebuild
first_after AS (
  SELECT DISTINCT ON (i.label, se.evse_id) i.label, se.evse_id, se.previous_status
  FROM instants i
  JOIN status_events se ON se.observed_at > i.t
  ORDER BY i.label, se.evse_id, se.observed_at
),
evse_at AS (
  SELECT i.label, l.operator_id, e.location_id,
         CASE WHEN fa.evse_id IS NULL THEN e.status ELSE fa.previous_status END AS status
  FROM instants i
  JOIN evses e ON e.first_seen_at <= i.t AND (e.removed_at IS NULL OR e.removed_at > i.t)
  JOIN locations l ON l.id = e.location_id
   AND l.publish AND NOT l.is_test
   AND l.first_seen_at <= i.t AND (l.removed_at IS NULL OR l.removed_at > i.t)
  LEFT JOIN first_after fa ON fa.label = i.label AND fa.evse_id = e.id
),
at_counts AS (
  SELECT label, operator_id,
         jsonb_object_agg(coalesce(status, 'NONE'), n ORDER BY status) AS evses,
         jsonb_object_agg(coalesce(status, 'NONE'), s ORDER BY status) AS stations
  FROM (
    SELECT label, operator_id, status, count(*) AS n, count(DISTINCT location_id) AS s
    FROM evse_at GROUP BY 1, 2, 3
  ) g
  GROUP BY label, operator_id
),
sync_changes AS (
  SELECT se.sync_run_id, min(se.observed_at) AS observed_at, l.operator_id,
         max(se.source_last_updated) AS last_change_at
  FROM status_events se
  JOIN evses e ON e.id = se.evse_id
  JOIN locations l ON l.id = e.location_id
  GROUP BY se.sync_run_id, l.operator_id
),
hb_at AS (
  SELECT DISTINCT ON (i.label, sc.operator_id) i.label, sc.operator_id, sc.last_change_at
  FROM instants i
  JOIN sync_changes sc ON sc.observed_at <= i.t
  ORDER BY i.label, sc.operator_id, sc.observed_at DESC
),
-- a hole is more than 15 minutes between two dynamic syncs that read the feed (ok, or
-- not_modified: the feed had not changed); failed attempts inside it are counted
gaps AS (
  SELECT prev, started_at,
         (SELECT count(*) FROM sync_runs f
          WHERE f.feed = 'dynamic' AND f.outcome = 'failed'
            AND f.started_at > x.prev AND f.started_at < x.started_at) AS failed,
         (SELECT max(f.started_at) FROM sync_runs f
          WHERE f.feed = 'dynamic' AND f.started_at > x.prev AND f.started_at < x.started_at)
           AS last_attempt
  FROM (
    SELECT started_at, lag(started_at) OVER (ORDER BY started_at) AS prev
    FROM sync_runs WHERE feed = 'dynamic' AND outcome IN ('ok', 'not_modified')
  ) x
  WHERE started_at - prev > interval '15 minutes'
)
SELECT jsonb_build_object(
  'snapshot_at', to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
  'source', 'dev database (ilektron-db-1): evses, locations, operators, operator_heartbeats,'
            ' status_events, sync_runs',
  'status_events', (
    SELECT jsonb_build_object('rows', count(*), 'first', min(observed_at), 'last', max(observed_at))
    FROM status_events
  ),
  'collector_gaps', (
    SELECT jsonb_agg(jsonb_build_object('last_read_before', prev, 'first_read_after', started_at,
                                        'failed_inside', failed, 'last_attempt_inside', last_attempt)
                     ORDER BY started_at)
    FROM gaps
  ),
  'now', (
    SELECT jsonb_agg(jsonb_build_object(
      'operator_id', op.id, 'operator', op.name, 'party', op.party,
      'last_change_at', oh.last_change_at, 'checked_at', oh.checked_at,
      'evses', nc.evses, 'stations', nc.stations) ORDER BY op.id)
    FROM now_counts nc
    JOIN op ON op.id = nc.operator_id
    LEFT JOIN operator_heartbeats oh ON oh.operator_id = nc.operator_id
  ),
  'heartbeats_now', (
    SELECT jsonb_agg(jsonb_build_object(
      'operator_id', oh.operator_id, 'last_change_at', oh.last_change_at,
      'rebuilt', hb.last_change_at) ORDER BY oh.operator_id)
    FROM operator_heartbeats oh
    LEFT JOIN hb_at hb ON hb.label = 'now' AND hb.operator_id = oh.operator_id
  ),
  'instants', (
    SELECT jsonb_agg(jsonb_build_object(
      'label', i.label, 'at', i.t,
      'operators', (
        SELECT jsonb_agg(jsonb_build_object(
          'operator_id', op.id, 'operator', op.name, 'party', op.party,
          'last_change_at', hb.last_change_at,
          'evses', ac.evses, 'stations', ac.stations) ORDER BY op.id)
        FROM at_counts ac
        JOIN op ON op.id = ac.operator_id
        LEFT JOIN hb_at hb ON hb.label = ac.label AND hb.operator_id = ac.operator_id
        WHERE ac.label = i.label
      )) ORDER BY i.t)
    FROM instants i
  )
);
SQL
# One line from psql; keep it readable and end it with a newline.
python3 - "$OUT/snapshot.raw.json" "$OUT/snapshot.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
with open(sys.argv[2], "w") as f:
    json.dump(d, f, indent=1, ensure_ascii=False)
    f.write("\n")
hb = d["heartbeats_now"]
same = sum(h["last_change_at"] == h["rebuilt"] for h in hb)
print(f'snapshot {d["snapshot_at"]}: {sum(len(i["operators"] or []) for i in d["instants"])} '
      f'operator rows over {len(d["instants"])} instants; rebuilt last_change_at matches '
      f'operator_heartbeats for {same} of {len(hb)} operators')
PY
rm "$OUT/snapshot.raw.json"
