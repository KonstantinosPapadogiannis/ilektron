# Decision 2 of Φ5: the N1 rule at night (25/12/2026)

The Φ5-T1 mockup found that rule N1 stopped at 23:00 (open decision 2 in
`design/mockup-map-station/README.md`). From 23:00 to 07:00 Athens time no operator was
stale, so the EVSEs of operators that had sent nothing for hours, or never, showed their
last status as if it were live. The owner approved option A on 25/12/2026: the night does
not count as silence, but it does not clear a silence that was already there either. By
night an operator is stale if it never changed or its last change is before 21:00, two
hours before the most recent 23:00. The day rule is unchanged. The code is one commit,
`cfcd013`, with ADR 0031.

This folder checks the change on the same input before and after, and on the dev API.
Everything ran on the morning of 25/12/2026 against the dev stack: the API (uvicorn
`--reload` on the working tree) and the dev database fed by the project's collector from
the live MYFAH feed, through Caddy (`:8740/api`). Times below are Athens time; the files
keep UTC.

## The files

| File | What |
|---|---|
| `snapshot.sh`, `snapshot.json` | Visible EVSEs (location published, not test, not removed; EVSE not removed), counted per operator and status, with their stations. Once from the live tables at 08:19:18Z with `operator_heartbeats` (`now`), and once at eleven past instants of the nights of 23 to 24/12 and 24 to 25/12, rebuilt from `status_events` (`instants`). Also the collector's holes |
| `compare.py`, `compare.txt` | `is_stale` of 5163a92 (before) and of cfcd013 (after), both loaded from git, on every instant of `snapshot.json`: AVAILABLE EVSEs and stations hidden, in total and per operator |
| `live.sh`, `day/` | The dev API at 08:19:18Z, right after the snapshot: that `ilektron-api-1` runs the new rule, the summary, all 44 pages of `?status=available` and `/v1/networks/blink` |
| `lint.txt`, `test.txt`, `test-int.txt` | `make lint`, `make test` (588 unit and 304 web tests) and `make test-int` (342) on cfcd013, all green |

## Why the comparison runs on rebuilt nights

The session ran by day. A heartbeat snapshot taken at 10:19 and judged at 23:30 would find
every operator quiet since the morning, so both rules would hide almost everyone at 22:59
and the comparison would say nothing. `snapshot.sh` therefore rebuilds the tables at past
instants that the collector covers:

- the status of an EVSE at T is the `previous_status` of its first event after T, or its
  status now if nothing came after T;
- the `last_change_at` of an operator at T is what the worker wrote at its last sync up to
  T with a transition for that operator: the largest `source_last_updated` of that sync's
  transitions, as `swap.py` writes it;
- a location or EVSE counts if it was first seen by T and not removed by T.

The rebuild run at snapshot time gives the same `last_change_at` as `operator_heartbeats`
for 45 of 45 operators, and the same EVSE counts per operator and status as the live
tables. It takes the `publish` and `is_test` flags as they are today, because the
database keeps no history of them.

The collector has two holes (successful reads of the dynamic feed, `snapshot.json`):

- 18/12 01:28 → 23/12 11:40: no read; 156 failed attempts from 07:27 to 22:22 on 18/12,
  then none;
- 25/12 04:27 → 09:56: no read; 7 failed attempts from 09:21 to 09:51.

The night of 23 to 24/12 is the first one covered from end to end. The night of 24 to 25/12
is covered up to 04:27, so it gives 02:30 and 02:36 but not 06:59 and 07:00.

## What compare.txt shows

AVAILABLE EVSEs (and stations with one) that the rule hides; "feed" is what the feed says,
before any masking:

| Athens | AVAILABLE (feed) | hidden before | hidden after | stations before | stations after |
|---|---:|---:|---:|---:|---:|
| 23/12 22:59 | 8,188 | 459 | 459 | 336 | 336 |
| 23/12 23:00 | 8,188 | 459 | 459 | 336 | 336 |
| 23/12 23:30 | 8,210 | 0 | 459 | 0 | 336 |
| 24/12 02:30 | 8,249 | 0 | 456 | 0 | 335 |
| 24/12 06:59 | 8,382 | 0 | 456 | 0 | 335 |
| 24/12 07:00 | 8,382 | 708 | 708 | 366 | 366 |
| 24/12 22:59 | 8,241 | 505 | 505 | 360 | 360 |
| 24/12 23:00 | 8,241 | 505 | 505 | 360 | 360 |
| 24/12 23:30 | 8,251 | 0 | 505 | 0 | 360 |
| 25/12 02:30 | 8,250 | 0 | 461 | 0 | 340 |
| 25/12 02:36 | 8,250 | 0 | 461 | 0 | 340 |
| 25/12 10:19, live | 8,572 | 534 | 534 | 363 | 363 |

1. **The old rule let go of everyone after 23:00 and took them back at 07:00.** On 23/12
   it hid 459 AVAILABLE EVSEs on 336 stations at 23:00, showed them as live a minute later
   and all night, and hid 708 at once at 07:00. The new rule hides at 23:30 what it hid at
   22:59. At 07:00 it adds 252 instead of 708.
2. **Continuous at 23:00.** At 22:59 and at 23:00 the two rules hide the same EVSEs on
   both nights, which is the boundary of ADR 0031.
3. **A change at night unmasks.** ΠΑΠΑΔΟΠΟΥΛΟΣ ΚΩΝΝΟΣ ΚΑΙ ΣΙΑ ΟΕ (3 EVSEs, last change
   15:30) was hidden at 23:30 on 23/12. It changed at 01:12 and is shown at 02:30. That is
   the drop from 459 to 456.
4. **Most of what the night hides never changed at all.** 437 to 439 of the hidden
   EVSEs belong to the 21 or 22 operators without a single status change since the
   collector started. The largest are BLINK (246 AVAILABLE EVSEs on 192 stations),
   EVZIIIN (89), ChargePlus (46) and TotalEnergies (17). The rest, 17 to 68 EVSEs, belong
   to operators whose last change was before 21:00, such as DALAST (15) and AcroVolt (9).
5. **The numbers of 25/12 02:36, measured again.** 461 of 8,250 AVAILABLE EVSEs from
   operators quiet since before 21:00. 437 of them belong to operators that never
   changed, BLINK 246 of them. 340 of the 3,591 stations of `?status=available`. The first
   measurement, on the live tables that night and since lost, gave the same 461, 437, 246
   and 340, against totals of 8,251 and 3,590. The difference of one EVSE and one station
   was not traced; the rebuild cannot date the `publish` and `is_test` flags.
6. **By day nothing changed.** At 10:19 the two rules hide the same 534 EVSEs on 363
   stations: 437 of operators that never changed and 97 of five operators quiet for more
   than two hours.

## The dev API (day/)

`ilektron-api-1` imports `/app/packages/py-common/ilektron_common/staleness.py` with the
night rule (`is_stale(None, 25/12 23:30)` is `True`; the old rule said `False`). What it
served at 08:19:18Z equals what `compare.py` works out from the snapshot with the new rule:

- the summary: 10,211 EVSEs, effective `AVAILABLE` 8,038, `UNKNOWN` 1,116,
  `INOPERATIVE` 526, `CHARGING` 304, `OUTOFORDER` 227;
- `?status=available`: 3,374 stations on 44 pages, 8,038 AVAILABLE EVSEs, none stale,
  no BLINK station;
- `/v1/networks/blink`: 307 stations, all 500 EVSEs `UNKNOWN`.

This is by day, where the two rules agree.

## Still to do: the check on a real night

The rule's night branch is checked here on rebuilt tables. On the live API it has not been
checked yet, because the session ran by day. After 23:00, for example at 23:30 and at
02:30, and with the collector running:

```sh
docs/evidence/f5-d2-night-stale/snapshot.sh
docs/evidence/f5-d2-night-stale/live.sh night
python3 docs/evidence/f5-d2-night-stale/compare.py night > docs/evidence/f5-d2-night-stale/compare-night.txt
```

The night snapshot replaces `snapshot.json`, so keep a copy of this one as
`snapshot-day.json` first, or name the night one differently. This goes in a later commit.

## Side finding: the morning edge, unchanged

At 07:00 on 24/12 the day rule hides 252 AVAILABLE EVSEs of operators that changed after
21:00, but not in the two hours before 07:00. The largest is PlugQ Roaming: 190
EVSEs on 21 stations, last change 04:24. The others are FYSIKO AERIO ELLADOS (46 on one
station, 23:58), AcroVolt (9, 21:19), GR-LDL (4, 23:30) and ΠΑΠΑΔΟΠΟΥΛΟΣ ΚΩΝΝΟΣ ΚΑΙ ΣΙΑ ΟΕ
(3, 01:12). Both rules do this, since nothing changes at 07:00.
It bears on the threshold review that decision N1 asks for after 24 hours of collection.
Nothing is changed here.

## Rerun

```sh
make dev
docs/evidence/f5-d2-night-stale/snapshot.sh        # replaces snapshot.json with today's
docs/evidence/f5-d2-night-stale/live.sh day
python3 docs/evidence/f5-d2-night-stale/compare.py day > docs/evidence/f5-d2-night-stale/compare.txt
PYTEST_ADDOPTS=--tb=short make --no-print-directory lint test test-int
```

The rebuilt instants are fixed in `snapshot.sh`. They stay the same on a later run, as
long as `status_events` keeps those days. The live part describes the moment of the run.
