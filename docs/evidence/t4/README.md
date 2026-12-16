# T4 evidence: charging slip (section#plan)

Captured 2026-12-17 with `design/tools/shot-home.cjs` (headless Chromium 1255,
device scale factor 1) against the dev stack behind Caddy on :8740. The script now
also writes `<prefix>-slip.png`, a clip of `#plan` taken from the full page so the
sticky header does not cover it.

| File | What it shows |
|---|---|
| `compare-slip-1440.png` | the slip in `design/reference-desktop-full.png` above, T4 with the fixture API below, same crop |
| `compare-slip-390.png` | the slip in `design/reference-mobile-full.png` left, T4 with the fixture API right |
| `home-1440-fixture.png` | `/`, full page at 1440, fixture API: hero, planner and slip, then the footer (T5–T8 follow) |
| `slip-1440-en-fixture.png` | `/en`, the slip at 1440, fixture API |
| `slip-1440-live.png` | `/`, the slip at 1440, live API |
| `slip-390-live.png` | `/`, the slip at 390, live API |
| `shots.log` | width, path, page height, horizontal overflow and API log of each run |

## Fixture and live

- **Live.** `/handover/points`, `/vehicles`, `/stations/summary` and
  `/handover/plan` do not exist yet and answer 404 `application/problem+json`. The
  planner cannot plan without its lists, so no plan request goes out. The slip shows
  `common.loadFail`, "…" in each stub field as the mockup does, and an empty map
  with the OpenStreetMap credit.
- **Fixture.** `--fixture` now also answers `POST /handover/plan` with the reference
  slip: Tesla Model Y Long Range AWD Launch Series at Athens airport, 20 → 80 %,
  45 kWh, +269 km, 213 stations within 15 km and the six DEI blue and nrg options.
  The station coordinates were read off the reference map, not surveyed. The vehicle
  variant became "Long Range AWD Launch Series", as the reference slip shows it. These
  values exist for layout comparison only: they are not live data.

## How the slip gets its data

- On load the planner plans once with its defaults (`DEFAULT_POINT` `ath-airport`,
  `DEFAULT_VEHICLE`, 20 → 80 %) as soon as the points and the models are in. That request does
  not move the page. A plan the user asks for scrolls to `#plan` and focuses it.
- The car, point and charge in the stub come from the query the planner sent, so they
  appear at once. Energy, range, the note, the rows and the pins come only from the
  plan response.
- `POST /api/v1/handover/plan` sends
  `{vehicle_id, soc_from, soc_to, radius_km, limit, point}` or `{…, lat, lon}` for "my
  location". The body and the response type (`HandoverPlan` in
  `src/lib/api/types.ts`) mirror the mockup's request and fields. They are an
  assumption until Φ3 defines the endpoint and must be checked then.
- Socket names come from the OCPI codes (`T2`, `T2_COMBO`, `CHADEMO`, `DOMESTIC_F`)
  through `sockets.*` in the i18n files. An unknown code is shown as-is.

## Differences from the reference

1. **Map.** The reference draws Leaflet with Stadia/OpenMapTiles tiles and zoom
   buttons. T4 draws the same pins on their true relative positions (an
   equirectangular plot scaled by cos(latitude)) on the asphalt background, with no
   basemap and no zoom. The target is MapLibre with a Protomaps PMTiles extract (ADR
   0003). That waits for approval of the extract's size and licences, so
   `maplibre-gl` and `pmtiles` are not installed yet. The credit already links to
   the OpenStreetMap copyright page, where MapLibre's attribution control will sit.
2. **Origin pin.** The yellow diamond for the handover point is drawn under pins 1
   and 2, which are 140 and 170 m away. In the reference the airport label sits there.
3. **Skip link.** On the home page it reads `home.skipToPlan` and goes to `#plan`, as
   in the mockup. On other pages it still goes to `#main`.

## Checks

- `pnpm -s exec vitest run`: 12 files, 142 tests pass. `Home.test.tsx` covers the
  auto plan and its POST body, the stub, the rows (logo alt, socket names, 24/7,
  pick, minutes, directions link), computing with `aria-busy` and the button held,
  error and retry, empty and the 40 km widen, lists that fail, "my location", the row
  and pin highlight and `/en`. `SiteHeader.test.tsx` covers the skip link.
- `pnpm build` (tsc and Vite) passes.
- Horizontal overflow is 0 at 1440 and 390, in Greek and English, live and fixture.
- With the fixture each page load sends one `POST /handover/plan`. The
  `ERR_ABORTED` lines for the GETs come from React StrictMode in dev, as in T3.

## Commands

```sh
cd apps/web && pnpm -s exec vitest run && pnpm build
node design/tools/shot-home.cjs 1440 "$OUT/fixture-1440" --fixture
node design/tools/shot-home.cjs 390 "$OUT/fixture-390" --fixture
node design/tools/shot-home.cjs 1440 "$OUT/fixture-en-1440" --fixture --path=/en
node design/tools/shot-home.cjs 1440 "$OUT/live-1440"
node design/tools/shot-home.cjs 390 "$OUT/live-390"
```
