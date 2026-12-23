# Φ4: the screenshot fixture in today's API shapes

`design/tools/fixture.cjs` answers `/api/v1` for `shot-home.cjs --fixture` and
`audit.cjs --fixture` with the values the approved reference shows. Three of its answers
predated Φ3 and no longer matched `apps/web/src/lib/api/openapi.json`, so fixture mode broke
the home page. Run on 23/12/2026 against the dev stack through Caddy (:8740).

| Path | Before | Now (schema) |
|---|---|---|
| `/networks` | a bare list of `{slug, name, stations, dc_stations, max_dc_kw, website}` | `NetworkList`: `{items: [NetworkOut]}`, `{slug, display_name, station_count}` |
| `/meta` | `{myfah: {updated_at, stations}}` | `MetaOut`: `api_version`, `sync_status.latest` (two `SyncRunOut`, outcome `ok`), `sources` (the live API's three) |
| `/stations/summary` | `total`, no EVSE or brand counts | `SummaryOut`: `total_stations`; `total_evses` 0 and `evses_by_effective_status` empty, since the page prints neither; `stations_by_brand` repeats the networks below |
| `/enquiries/token` | missing (404) | `EnquiryTokenOut`, so the contact form mounts as it does live; never sent |

The reference's counts are unchanged: the same 33 networks with the same station counts, the
same 4,591 stations and the same update time (made up for the fixture, as before; the reference
prints none). The networks' DC and strongest-charger figures are gone because `NetworkOut` and
the table no longer have them. The comment on `/vehicles` said the fleet button reads (23); it
reads (13), the fixture's count, and now says so.

- `before-1440.json`: `shot-home.cjs 1440 … --fixture` with the fixture at `d6d13fc`, run from a
  copy of the two scripts. The page rendered nothing (`height` 0): React Query refused the
  undefined `["networks"]` data, `<Stamp>` threw `Cannot read properties of undefined (reading
  'latest')` (`pageerror`), and `/enquiries/token` answered 404.
- `fixture-1440.json`, `fixture-390.json`: the same with this fixture. No `pageerror`, no
  console error or warning; height 9,102 and 13,199 px, no horizontal overflow, the slip's map
  drawn.
- `live-1440.json`: `shot-home.cjs 1440 …` against the real API, for comparison. The six
  `net::ERR_ABORTED` requests of both fixture runs appear here too: React Query cancels the first
  round of requests when StrictMode remounts in the dev server, and asks again. The live run's
  404 on `/handover/points` is expected until Φ4-T2.
- `fixture-1440-networks.png`, `fixture-390-networks.png`: the networks section in fixture mode,
  with the stamp «Στοιχεία ΜΥΦΑΗ, τελευταία ενημέρωση 16 Δεκεμβρίου 2026, 14:32, 4.591
  σταθμοί.» and the twelve rows of the reference. Fixture values, not live data.

No application code changed, so the test suites were not rerun for this step; the last counts
are those of `docs/evidence/f4-t1/` (233 unit, 206 integration, 199 web).
