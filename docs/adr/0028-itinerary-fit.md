# 0028. The route fit (M3): energy for a route, and stops along its corridor

Status: Accepted for the API. Decided in Φ4-T5 (24/12/2026). Κωνσταντίνος approved the ferry
note's copy and `stop_soc_to_pct` 80 on 24/12/2026. The MCP tool `ev_fit` is
deferred to the MCP phase. There is no UI: a screen needs an approved mockup first.

## Context
brief/features.md §M3 asks whether a vehicle reaches a destination on its charge. If it does
not, M3 asks for stops along the way, ranked by M2 (ADR 0026). A route that needs a ferry stops
at the port, with a note. ADR 0026's roads read OSRM's `/table/` only, and M3 needs the route
itself.

## Decision

### Energy (domain/fit/energy.py)
- `E = km × (kWh/100 km) / 100 × (1 + margin)`, rounded up to the Wh.
- Available is `usable × (soc_from − soc_min) / 100`, never below 0, rounded down to the Wh.
- It fits when E ≤ available. The answer also gives the shortfall, the reach (available ÷ energy
  per km, rounded down to the metre) and the arrival SoC (rounded down to 0.1, only when it fits).
- The arithmetic is Decimal-exact. The golden case from the brief is a test: 77 kWh,
  17 kWh/100 km, 250 km, margin 15 %, 90 → 10 % gives 48.875 needed, 61.6 available, a fit.
- soc_min 10 % and margin 15 % are assumptions. They live in `config/fit.yaml`, a request may
  override them, and the answer states the values it used (`settings`).

### The route and the ferry (ranking/roads.py, domain/fit/route.py)
- `OsrmRouter.route` calls `/route/v1/driving` with `steps=true&geometries=geojson`. When OSRM
  answers `NoRoute`, the fit returns 422 `no_route`. Any other failure returns 503
  `routing_unavailable`, as in the rank.
- Checked on the live OSRM v26.6.1 car profile, Piraeus → Heraklion: one step has `mode:
  "ferry"`, 328,194 m, named «Πειραιάς - Ηράκλειο» (`live.txt` §0). `land()` keeps the steps up
  to the first ferry. The port is the ferry step's first coordinate.
- With a ferry the fit ends at the port (`route.ends_at = "port"`). It adds `ferry` and a note
  (el/en): «Η διαδρομή συνεχίζει με πλοίο (…). Ο υπολογισμός σταματά στο λιμάνι: δεν λογαριάζει
  φόρτιση στο πλοίο ούτε τη διαδρομή μετά την αποβίβαση.» This copy was approved on 24/12/2026.

### Stops along the corridor
They are computed only when the charge falls short.
- **The search area.** We cut the road line at the reach (`cut()`, by haversine length) and
  search with `ST_DWithin` around that cut line. A station past the reach could not be reached
  anyway.
- **The corridor width is 3 km.** The source is AFIR, Regulation (EU) 2023/1804, Art. 2(3)(a):
  a station counts as on the TEN-T road if it lies "within 3 km driving distance from the
  nearest exit". A straight-line buffer of 3 km contains every station within 3 km of driving.
  The value is `corridor_km` in `config/fit.yaml`, and a request may set it from 1 to 20.
- **Ranking.** M2's `rank_from` runs on a `Corridor(start, line)`, with the same `Asked` as the
  rank. For each station we take two table calls in parallel: start → station (`legs`) and
  station → end (`legs_to`). The detour is `max(0, a + b − direct)`, and that detour is the
  drive term of M2's cost. A station is dropped when OSRM has no road to it, or when its road
  distance from the start is beyond the reach.
- **The charge at a stop.** It is timed from soc_min to `stop_soc_to_pct` (80, our choice and
  not a measurement, approved 24/12/2026), which makes it an upper bound. The answer lists this as an assumption.
- **The order.** Each stop says whether the rest of the route fits after that charge
  (`then_fits`). Stops with `then_fits` come first, and the order within each group stays M2's.
  The list is then cut to `limit`. We added this rule because of a live finding: on Syntagma →
  Thessaloniki, chargers in Kifisia ranked first by cost and left 483 km to go.

### Shape and cost
- `POST /v1/itineraries/fit` runs under the `compute` rate-limit policy.
- One SQL statement when the route fits, two with stops (registered in the query-count
  registry, ADR 0019).
- 404 `vehicle_not_found`. 422 `soc_at_floor` when soc_from or the stop target is not above
  soc_min. 422 `validation_failed` when the origin and the destination are the same.
- Live timings: Syntagma → Thessaloniki with stops 0.20–0.26 s, a fit with no stops about
  0.015 s.

## Consequences and limits
- It plans one stop, not several. When no single stop is enough (the B 250 e to Thessaloniki),
  every stop says `then_fits: false`. Multi-stop planning is future work.
- The opening-hours check inside the rank uses now + the detour, not the arrival time at the
  stop.
- Consumption is an average, with no elevation, speed or temperature. Weather is M19 (Φ4β).
- MCP `ev_fit` reuses this endpoint in the MCP phase.
