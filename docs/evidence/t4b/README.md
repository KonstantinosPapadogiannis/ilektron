# T4b evidence: loading and failure states, and the basemap

Captured 2026-12-17 with `design/tools/shot-home.cjs` (headless Chromium 1255 with
SwiftShader, so MapLibre draws without a GPU) against the dev stack behind Caddy on
:8740. The design is `design/mockup-states/`; this is its build in `apps/web`.

| File | State | API |
|---|---|---|
| `live-1440-full.png`, `live-390-full.png`, `live-*-slip.png` | the lists fail: planner with dashed blank selects, the reason and one retry; slip with dotted blanks, "the slip is still blank" and its own retry; still, dashed empty rows | live (the Φ3 endpoints answer 404) |
| `lists-1440-full.png`, `lists-*-slip.png` | the lists are on their way: selects sweep, grey button, rows sweep, blanks breathe | live, with `--hold` on points, vehicles and summary |
| `computing-*-slip.png` | the plan is on its way: car, point and charge ink in from the query; a bar where energy and range will go; "searching within 15 km of the point" | fixture, `--hold=/handover/plan` |
| `planfail-*-slip.png` | the plan request fails: "the plan was not computed", why, one retry; empty rows stay still | fixture, `--fail=/handover/plan` |
| `plan-1440-full.png`, `plan-*-slip.png`, `plan-en-1440-slip.png` | the plan: rows, logos and pins on the basemap | fixture |

Every run: map drawn, horizontal overflow 0, no page errors. The console shows only the
expected 404 and 500 responses.

## Fixture values

`--fixture` answers with the reference slip (Tesla Model Y at Athens airport, 20 → 80 %,
six DEI blue and nrg options). The station coordinates were read off the reference map,
not surveyed. These values are for layout only; they are not live data.

## Basemap

- MapLibre GL 6.22 with the Protomaps `white` flavour, water tinted `#d5e1e7`, landcover
  left out (ESA WorldCover, not OSM). Loaded with `import()` only when the slip mounts.
- Tiles: `data/tiles/greece.pmtiles` (`make tiles`), served by Caddy at `/tiles/` with range
  requests (`206`, no re-encoding). Glyphs and sprites from `apps/web/public/map/`. Nothing
  loads from a third-party host.
- Credit: "© OpenStreetMap" on the map, linked to the copyright page; the footer names
  OpenStreetMap (ODbL) and Protomaps.
- Without WebGL or the tiles (e.g. Vite opened directly on :5273), the slip falls back to
  the plain pin plot. Tests run that path (`setupTests.ts` mocks the basemap).
- In the plan, the handover point sits above the station pins. Stations 1 and 2 are
  140–170 m from it, so at the zoom that also fits Koropi they sit under it; the row under
  the pointer brings its pin to the front.
