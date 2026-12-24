# Φ4-T2: handover points (ADR 0025)

The 10 handover points of the old repo, each placed on an OpenStreetMap element with
its source, in `config/handover_points.yaml`. The worker writes them into
`handover_points` (migration 0008) at startup. They are served with the chargers around
them by `GET /v1/handover/points?radius_km=` and `GET /v1/handover/points/{id}`. The
board, the planner's origins and the slip now read live data.

Run on 24/12/2026 against the dev stack:
- `make dev`: the API with `--reload`;
- the database migrated from 0007 to 0008 and the worker restarted;
- OSRM up with `make routing`.

## The files
**The old points and the OSM check**
- `old-points.json`: the old repo's 10 points (`ev-charging-station-monitor`, branch
  `redesign`, commit `c349b19`, `backend/app/services/public_data.py` lines 243–254, no
  source given), kept for comparison.
- `osm-check.txt`: `make handover-points-check ARGS="--compare
  docs/evidence/f4-t2/old-points.json"`. Exit 0, «10 of 10 points match their elements.»
  For each point it lists:
  - its element and that element's position;
  - the file's position, 0.1 to 0.6 m from the element;
  - the element's tags;
  - the car-rental desks within 300 m;
  - how far the old point is, and the desks near the old point.
- `osm-check-3000.txt`: the same check, with `--radius 3000`. It gives Piraeus's distance
  from every ferry terminal by gate:
  - E4–E6: 170–263 m;
  - E3 and E7–E9: 355–654 m;
  - E2: 722–1,176 m;
  - E1: 1,374–1,767 m.
- `postgis-crosscheck.sql` → `postgis-crosscheck.txt`: the same figures, recomputed in
  PostGIS independently of the script.
  - §1: `ST_Centroid` of the four terminal outlines equals the file to 5 decimals, and
    `ST_Contains` holds for each.
  - §2: Larissis is 4.9 m from the railway building. Athens has 3 desks at 52–60 m.
    Thessaloniki has 8 at 25–246 m.

**The table, live**
- `migrate.txt`: `make migrate`, `0007 -> 0008`.
- `worker-start.txt`: the worker's restart. «handover points», written 10, deleted 0,
  comes before the first static sync. Below it is the table as written, in the file's
  order.
- `live.sh` → `live.txt`: through Caddy (:8740).
  - §1: the board's request (`radius_km=10`), with the cache emptied first. 200, no `Age`,
    10 points with their counts: Athens 111 / 30 / 18, Larissis 567 / 170 / 102,
    Rhodes 23 / 7 / 5.
  - §2: the same request again: `Age: 2`, same body.
  - §3: `ath-airport` on its own equals its row in the list at 10, 15 and 40 km (111,
    203 and 1,068 stations).
  - §4: `kos-airport` gives 404 `not_found` with its title and `instance`. `ATH`,
    `ath_airport`, and a `radius_km` of 0, 51 or 2.5 give 422 `validation_failed`.
  - §5: the served OpenAPI document equals the committed one apart from `servers`.
  - §6: OSRM.
    - Syntagma to Athens airport: 35.1 km, 33.1 min.
    - The table of the six Attica points: Ok.
    - The farthest snap from a point to the road graph: 82 m.
  - §7: medians of 15. The list takes 30 ms when computed and 2.9 ms from the cache.
    One point takes 6.7 ms.
- `points.sql` → `points.txt`: the list query as the router sends it.
  - The plan, without per-node timers: a sequential scan of the 10 points, and for each
    an index scan of `ix_locations_geom` (205 locations at 10 km).
  - Execution 35 ms. psql timed the plain query at 22.6–26.3 ms over five runs.

**Tests and lint**
- `test.txt`: 341 Python unit tests and 250 web tests, all passed.
- `test-int.txt`: 235 integration tests against Postgres (`ilektron_test`) and Redis
  (db 15), all passed. Among them:
  - the two endpoints (17 tests);
  - the worker's write against the real schema (4);
  - each endpoint's rate-limit policy and its one SQL statement;
  - the migration's table.
- `lint.txt`: `make lint`, exit 0. Also `mypy --strict` on the router, schemas, loader
  and model, and ruff on the check script.

**Screenshots**
These come from `design/tools/shot-home.cjs`, run against the real API with no fixture.
Only the shots that show T2 are kept; the rest of the page is unchanged.
- `live-1440-points.png`, `live-390-points.png`, `live-en-1440-points.png`: the board,
  with the live counts of `live.txt` §1, in Greek and English. At 390 px it shows the
  chargers' column only, as the approved mockup does.
- `live-1440-fold.png`: the planner, with its first origin, Athens airport, from the
  live list.
- `live-1440-slip.png`: the slip's error state, with the map around Athens. It stays
  this way until T4, because `POST /v1/handover/plan` does not exist yet.

The script logged 200 for `/api/v1/handover/points`. It logged 404 for
`/api/v1/handover/plan`, as expected until T4.

## The plan's T2, point by point

| T2 asks | State | Evidence |
|---|---|---|
| `make routing` | Done: OSRM healthy on 127.0.0.1:8714; a route and a table between the points | `live.txt` §6 |
| `config/handover_points.yaml` from the old repo's 10 points | Done: the same 10 places, in the same order | `old-points.json`; `osm-check.txt` |
| A source for every coordinate, none made up | Done: each row is an OSM element, checked by the script and again in PostGIS | `osm-check.txt`; `postgis-crosscheck.txt`; `test_every_repo_point_cites_an_openstreetmap_element` |
| The table (plan §2.3) | Done: migration 0008; `altitude_m` waits for Φ4β | `migrate.txt`; `test_migrations.py` in `test-int.txt` |
| `GET /v1/handover/points`, the web asks for `radius_km=10` | Done: `read` policy, one statement, 60 s cache per radius | `live.txt` §1, §2, §7; `test_handover_integration.py` |
| `GET /v1/handover/points/{id}` | Done: 404 for an unknown slug, 422 for one that is not a slug | `live.txt` §3, §4 |
| id, name, name_en?, stations, dc_stations, dc_50kw_plus within the radius | Done, plus `kind`, `lat`, `lon` and `source`. `name_en` is always present | `live.txt` §1; `schema.d.ts` |
| The web reads it | Done: `HandoverPoint` comes from the generated schema | `live-*-points.png`; `test.txt` |

## Found on the way
- **A file without points would have emptied the board.** These files gave an empty
  list:
  - an empty file;
  - `points:` with no rows;
  - a misspelt top-level key (`point:`).

  The writer deletes every point the file does not name, so the next worker start would
  have deleted all 10. Such files are now refused, and the table keeps its rows. The
  tests are `test_a_file_without_points_is_refused`, five cases; they failed before the
  fix and pass after it.
- **Notes in the file that the measurements did not bear out.** All are corrected from
  the script's output:
  - Larissis is 5 m from the railway building, not 7 m.
  - Thessaloniki has 8 desks at 25–246 m, not «25–40 m».
  - The header said that only Athens had desks within 300 m of the old points. That holds
    for the airports only: the old Piraeus point had one at 79 m, and the old Rafina point
    one at 208 m.
  - An earlier note put every Piraeus gate within 0.8 km. Gate E1 is 1.4–1.8 km away
    (`osm-check-3000.txt`).
- **The new points have fewer desks nearby at the ports.** The old Piraeus and Rafina
  points each had a desk within 300 m; the new ones have none. The board counts
  chargers, not desks, and the points name the places themselves (ADR 0025).
- **A stale comment in the slip.** `SlipMap.tsx` said that `/handover/points` has no
  coordinates. The comment is corrected. Drawing the search ring from the point's own
  position is left for T4, which changes the slip anyway.
- **EXPLAIN's per-node timers.** With them, the plan took several times longer than the
  query: thousands of inner loops are timed. `points.txt` uses `TIMING OFF`, and psql's
  own timings of the plain query agree with it.
