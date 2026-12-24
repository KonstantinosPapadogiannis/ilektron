# 0025. Handover points: OpenStreetMap elements in a file, counted in one query

Status: Accepted. Decided in Φ4-T2 (24/12/2026). The board, the planner and the slip are the
approved mockup's; no copy changed.

## Context
The home page reads `GET /v1/handover/points` (`useHandoverPoints`) for three things: the board
«Πού παραδίδετε σήμερα;», the planner's list of origins and the slip's map. Until now the
endpoint did not exist, and all three showed their error state.

The old repo hard-coded 10 points (`HANDOVER_POINTS`, `backend/app/services/public_data.py` at
`c349b19`, branch `redesign`), with no source for any coordinate. It counted the chargers
around them with 30 queries (plan §1.3, gaps 6 and 11). The plan gives the table
(`handover_points`: slug, name_el, name_en, kind, geom, altitude_m, source; §2.3) and the two
reads (§2.4). The project rule is that no coordinate is typed in without a source.

Measured against OpenStreetMap, the old airport points are aerodrome reference points. They are
533 m (Rhodes) to 1,221 m (Chania) from the passenger terminal, where a car is handed over. The
other five are 40 m (Larissis) to 729 m (Piraeus) from the elements chosen below.

## Decision
**The file.** `config/handover_points.yaml` holds the same 10 places, in the old order. Each row
has `slug`, `name_el`, `name_en`, `kind` (airport, port, rail, city), `lat`, `lon`, `source`
and `notes`. Every coordinate is an OSM element's, read from the extract the road graph is built
from (`data/osrm/greece-latest.osm.pbf`, Geofabrik, replicated to 2026-12-15T21:21:14Z):
- A node gives its own position.
- A terminal mapped only as an outline gives its centroid (PostGIS `ST_Centroid`), which has to
  fall inside the outline.
- Positions are rounded to 5 decimals, about 1 m.

Where each point is:
- **Airports** are the passenger terminal: the outline at Athens, Heraklion, Chania and Rhodes,
  the node «T1» at Thessaloniki. The nearest car-rental desk in OSM (`amenity=car_rental`) is
  25 to 93 m from each. Of the old airport points, only Athens had a desk within 300 m.
- **Piraeus** is the metro station «Πειραιάς». OSM has no single node for the port. The
  station's distance from the ferry terminals:
  - 170 to 263 m from gates E4 to E6;
  - 355 to 654 m from E3 and E7 to E9;
  - 722 to 1,176 m from E2;
  - 1,374 to 1,767 m from E1.
- **Rafina** is its ferry terminal node.
- **Larissis** and **Syntagma** are their metro station nodes. Larissis is 5 m from the outline of
  the railway station's building.
- **Glyfada** is its `place=suburb` node.

Each row says in `notes` which element it is and why. `altitude_m` waits for Φ4β (M19), which
needs it with its own source.

**The check.** `infra/scripts/handover_points_osm.py` (`make handover-points-check`) reads the
extract with pyosmium 4.4.0, in a throwaway environment (`uv run --no-project --with`). It
fails a row in three cases:
- its `source` is not an element of the extract;
- its `lat`/`lon` is not the element's position, rounded;
- a centroid falls outside its outline.

It also lists the car-rental desks, ferry terminals and stations within `--radius` (300 m), and
with `--compare` it does the same for another set of points. It is not part of `make test`:
the extract is 329 MB and lives outside git. Run it after adding or moving a point. An
independent PostGIS run (`ST_Centroid`, `ST_Contains`, geography distances) gave the same
figures.

**The loader.** The worker reads the file once at startup, before the first sync, into
`handover_points` (migration 0008). `make handover-points` does the same by hand.
- The file is checked strictly, since we write it. These stop the load:
  - an unknown key;
  - a slug that is not lower-case words and dashes, or that repeats;
  - a kind outside the four;
  - a blank name;
  - a `source` that is not https;
  - a position outside 34–42 N, 19–30 E (the planner's bounds for Greece).
- A file with no points, or with a top-level key other than `points`, is refused too. The writer
  deletes every point the file does not name, so such a file would empty the board.
- The write is one transaction under an advisory lock. Each point is upserted by slug with its
  place in the file, and the rest are deleted.
- A failed load is logged, never fatal. The table keeps its last good rows.

The table has no spatial index. Ten rows are scanned, and the GiST index on `locations.geom`
does the work (`points.txt`: 35 ms for all ten at 10 km).

**The reads.**
- `GET /v1/handover/points?radius_km=` lists the points in the file's order.
- `GET /v1/handover/points/{id}` gives one.
- Each point carries `id` (the slug), `name`, `name_en`, `kind`, `lat`, `lon`, `source` and
  three counts within the radius:
  - `stations`: visible locations (published, not a test, not removed) with a live EVSE;
  - `dc_stations`: those of them with a live DC connector;
  - `dc_50kw_plus`: those whose strongest live DC connector is 50 kW or more.

  These are `/stations/summary`'s rules. A DC connector of unknown power counts as DC, never as
  50 kW+.
- Distances are on the spheroid (`ST_DWithin` on geography).
- Each read is one statement (ADR 0019): a lateral subquery per point, which gives a point with
  no station its zeros.
- `radius_km` is a whole number from 1 to 50, 10 by default (the board's `BOARD_RADIUS_KM`).
  The whole-number rule keeps the cache keys to 50.
- The list is cached in Redis for 60 s per radius, with `Age`, as the summary is (ADR 0015).
  One point is not cached.
- Errors:
  - An id that is not a slug gets 422 `validation_failed`, as does a radius out of range.
  - An unknown slug gets 404 `not_found` with its `instance`.
- Both reads have the `read` rate-limit policy.

**The web** takes `HandoverPoint` from the generated schema. `name_en` is always present, and
`pointName()` falls back to Greek on an empty string.

## Consequences
- The board, the planner's origins and the slip's map now have live data. `POST
  /v1/handover/plan` (Φ4-T4) is still missing, so a plan still ends in its error state.
- The slip draws the search ring around a point from the plan's own answer. Now that
  `/handover/points` has coordinates, T4 can draw it from the point, before the first plan.
- The counts can lag by up to a minute. The list has no `ETag` or `Cache-Control`, like the
  summary's (ADR 0015). The web fetches it once per visit and does not poll it.
- Moving a point is an edit of the file and a worker restart. A slug is never reused for another
  place, since links and plans name it.
- Rules for the table and the endpoints are held by tests:
  - `test_handover_points.py` (26) and `test_handover_points_integration.py` (4);
  - `test_handover_integration.py` (17);
  - the query-count and rate-limit tests.

  Nothing tests the check script itself. Its proof is its run against the extract, which a later
  edit could break unnoticed until the next run.
- Evidence: `docs/evidence/f4-t2/`.
