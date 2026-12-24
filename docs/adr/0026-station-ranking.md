# 0026. Station ranking (M2): a generalized cost on OSRM roads, and near on the station list

Status: Accepted. Decided in Φ4-T3 (24/12/2026). The explanation sentence of the brief is used
as written; the wording of the other explanation kinds is pending approval before T4 shows it.

## Context
features.md §M2 asks for one ranking of charging options:

`C = cost_€ + VOT × (t_drive + t_wait + t_charge) + λ_detour × km + λ_rel × (1 − uptime)`

The brief sets these rules:
- charging power is `min(vehicle curve, socket, OBC for AC)`, with losses as an explicit
  assumption;
- drive time comes from an OSRM or Valhalla table, never from a straight line;
- wait is 0 when the EVSE is AVAILABLE;
- the weights are shown as assumptions, and `λ_rel = 0` until M5 has uptime history;
- filters: socket type, public access, no OUTOFORDER/INOPERATIVE;
- the explanation comes from a template, not from the LLM.

Its test is the example «Ο Β κοστίζει 4,10 € περισσότερο αλλά γλιτώνει 18 λεπτά· με αξία
χρόνου 20 €/ώρα κερδίζει κατά 1,90 €.»

`POST /api/v1/stations/rank` is the endpoint, and `/api/v1/handover/plan` (T4) uses it.
ADR 0024 adds one constraint: 34 vehicles have no DC figures, and the planner must never
assume a power it does not have.

The old repo ranked by straight-line distance and a fixed charging power. None of its ranking
is kept. Its bounds for an origin are kept (lat 34–42, lon 19–30), and so is its port
vocabulary.

## Decision

### The request
`POST /v1/stations/rank` runs under the rate-limit policy `compute`. Its body:
- `vehicle_id`;
- `lat` and `lon` inside Greece's box (`ilektron_api/bounds.py`);
- `soc_from` and `soc_to` (1–100, `soc_to` above `soc_from`);
- `radius_km` 1–50, 15 when left out;
- `limit` 1–20, 6 when left out;
- `sockets` (`T2`, `T2_COMBO`, `CHADEMO`) and `public_only` (default true);
- `weights` (`vot_eur_h`, `detour_eur_km`).

Unknown fields are refused with 422, so a misspelt weight never goes silently unused. The
defaults of radius and limit are what the web planner already sends.

The departure is now (the `Now` dependency). `soc_from` is the state of charge at plug-in, so
the energy to drive to the station is not counted. The response says both.

### Reading the stations
One SQL statement (CTEs) reads, around the origin:
- the vehicle;
- the visible sites within the radius;
- their EVSEs and connectors, with `effective_status` from the operator's heartbeat (N1);
- the tariffs those connectors use.

The session is closed before the road tables, so a slow OSRM holds no pool connection. An
unknown `vehicle_id` is `404 vehicle_not_found`.

### Screening, then ranking
A station is screened before any road is asked for:
- **compatible:** a connector the car can plug into. The port map is `ccs`/`tesla_ccs` →
  `IEC_62196_T2_COMBO`, `chademo` → `CHADEMO`, `type2` → `IEC_62196_T2`, `type1` →
  `IEC_62196_T1`. No port is inferred from another; `DOMESTIC_F` is never offered.
- **in service:** OUTOFORDER, INOPERATIVE, PLANNED and REMOVED are out.
- **usable:** with `public_only`, CUSTOMERS and DISABLED parking is out. MOTORCYCLES parking
  is always out.

Only the stations that pass are routed to and priced. Each station that gives no option is
counted once, at the furthest stage any of its connectors reached:
`incompatible < out_of_service < restricted < unreachable < closed`. The response carries
those counts in `excluded`, which is what an empty state needs to say why.

### Charging time and losses
- **AC:** `P = phases_used × min(obc_kw / car_phases, connector_kw / connector_phases)`.
  - `phases_used = min(car_phases, connector_phases)`.
  - The connector's phases come from its power type, never from voltage × current.
- **DC:** power follows the vehicle's curve, capped by the connector's kW. It is summed over
  each 1 % of state of charge, at that step's midpoint.
- **No assumed power.** AC needs `obc_kw` and `ac_phases`. DC needs a curve, because
  `dc_max_kw` alone is not one. Without them that current has no plan, and `plans.ac` or
  `plans.dc` says why: `no_port`, `no_obc`, `no_phases` or `no_curve`. A curve the source marks
  as an estimate is used, and the response adds `dc_curve_estimated`.
- **Losses** are config, with their source, in `config/ranking.yaml`. They come from ADAC
  «Ladeverluste beim Elektroauto» (06.08.2026), at the upper end of each measured range, so
  times and bills err high:

  | Charging | Loss |
  |---|---|
  | AC below 4.1 kW | 24.2 % |
  | AC from 4.1 kW | 12.8 % |
  | AC from 11 kW | 7.0 % |
  | DC | 10 % |

  The battery takes `P × (1 − loss)`. The connector meters `stored / (1 − loss)`, which is the
  energy billed. The DC charger's own conversion loss (about 3 %) is taken to be before the
  meter.
- Connectors of unknown or sub-1 kW power are skipped.
- Minutes are whole and rounded up, and C uses those same minutes, so the explanation's
  arithmetic is exact.

### Roads
Drive time and distance come from an OSRM table: v26.6.1, MLD, the Geofabrik Greece extract,
`make routing`. It is one source (the origin) to the screened stations, in concurrent chunks
of 100 destinations, with a 3 s timeout.
- The client ignores proxy variables (`trust_env=False`).
- The API logs httpx at WARNING, because a table's URL carries the driver's origin.
- A destination with no route is `unreachable`.
- If OSRM is down, times out, answers non-200 or answers `code ≠ Ok`, the rank is
  `503 routing_unavailable`. There is never a straight-line fallback, and no `Retry-After`
  either, since when OSRM returns is unknown.
- The log names how many tables failed, how many were cancelled and the first cause, never a
  URL.
- Compose points the API at `http://osrm:5000`. The rest of the API does not depend on OSRM.

### Price and wait
- **Price:** the M1 engine prices each current tariff of the connector.
  - Its inputs are the billed kWh (to the Wh), the charge minutes, the start at arrival in the
    station's own time zone, and no parking.
  - With several tariffs, the rank uses the dearest, and the response shows the range (N3).
  - With no tariff, or a tariff not in EUR, the price is unknown, never guessed.
  - `vat_declared` says whether every tariff declared its VAT.
- **Wait:** AVAILABLE waits 0 minutes. CHARGING, BLOCKED, RESERVED and UNKNOWN (stale
  included) are kept, with an unknown wait.
- **Opening hours:** the window from arrival to the end of the charge must lie inside open
  time. Where the hours are not known, the station is kept and flagged `opening: unknown`.

### Order and the cost
- `money = dearest total + detour_eur_km × drive km`
- `C = money + vot_eur_h × (drive + wait + charge minutes) / 60`
- `λ_rel` is not configurable; the response lists `reliability_not_priced` until M5.
- Default weights live in `config/ranking.yaml`: VOT 20 €/h (the brief's example), detour
  0 €/km. A request may override each one; bounds are VOT 0–500 €/h with 2 decimals, detour
  0–10 €/km with 3. Weights per organisation wait for the organisation model.
- **The order is tiered:**
  1. known wait first;
  2. then known price;
  3. then C, compared exactly as `60 × C` in Decimal;
  4. then drive metres;
  5. then station id.

  An unknown wait or price cannot be priced into C, so it ranks after the known ones.
- Each station offers its best connector once, by the same key.

### The explanation
The first option is compared with the second only when both have a known wait and a known
price. Templates in `domain/ranking/explain.py` give the kind of comparison, the figures
(`extra_cost_eur`, `minutes_saved`, `time_value_eur`, `gain_eur`) and Greek and English text.
- The «costs more but saves time» sentence is the brief's.
- The others are pending approval: cheaper and faster, cheaper but slower, and a tie.
- The web will render the structured fields through i18n. The API's text is for MCP and
  voice.

### The response
`RankOut` carries:
- the vehicle (`dc_curve_is_default` included), the origin and the departure;
- the state-of-charge span and the radius;
- `energy_kwh`, `plans`, the weights used, `stations_considered` and `excluded`;
- the options;
- the explanation;
- `assumptions`: `departure_now`, `soc_from_at_plug_in`, `leaves_when_charged`,
  `reliability_not_priced` and `dc_curve_estimated`;
- `losses`, with its source;
- `road_data`, with its ODbL attribution and the extract's date.

Each option carries:
- `station`, `connector`, `drive`, `wait_minutes`;
- `charge` (minutes, kW, kWh billed, loss), `minutes` and `arrive_at`;
- `opening`, `price`, `money_eur` and `cost_eur`.

Money is exact inside the API and rounded to cents (half up) only in the response.

### Errors
- `404 vehicle_not_found`, `503 routing_unavailable`, and FastAPI's `422 validation_failed`.
- The problems leave `instance` to the error handler, so behind Caddy it names the path the
  client asked for (`/api/v1/stations/rank`).
- As on every route but `/readyz`, the problem responses are not declared in OpenAPI.

### near and bbox on GET /v1/stations
The list takes a place as `near=lon,lat` (the order of `bbox` and GeoJSON) with
`radius_km` 1–50, 10 when left out, or as `bbox`.
- **The box check:** `near` is checked against the same box as the rank's origin. All 4,345
  visible stations lie inside it, and the lat and lon ranges do not overlap, so a pair sent in
  the wrong order is always refused.
- **Problem codes (400):** `invalid_near`, `near_and_bbox` and `radius_without_near`, like
  `invalid_bbox`. A radius outside 1–50, or not whole, is 422.
- **Paging:** the area only narrows the list. Its clause sits inside the paging CTE, so the
  order (`last_updated`) and the cursor stay those of the whole list, and every page holds only
  stations in the area.

## Consequences
- T4's `POST /v1/handover/plan` is a call to this ranking from a point or a place.
  - Its empty state can say why, from `plans` and `excluded`.
  - It can show AC only, or say there is no DC plan, without assuming a power.
- The rank needs OSRM. Without `make routing` it answers 503, and nothing else breaks.
- `road_data.as_of` is set by hand (`prepare.sh` builds without `--data_version`). It must be
  edited whenever `make routing` runs on a newer extract.
- Reliability is not priced until M5 records uptime.
- Two copies of the explanation templates (API and web i18n) must stay in step until T4
  settles them.
- Known limits, deferred:
  - OSRM snaps an origin at sea to the nearest road, with no distance check.
  - uvicorn's access log keeps query strings, so `near` reaches the container log.
  - The cost and handover routers still set `instance` without `/api`.
  - A rank around Syntagma takes 0.22–0.34 s for 791 stations.
