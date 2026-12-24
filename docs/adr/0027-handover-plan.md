# 0027. The handover plan (M2): the rank from a point, each station's week, and the live slip

Status: Accepted. Decided in Φ4-T4 (24/12/2026). Κωνσταντίνος approved three things on
24/12/2026: the slip's copy, the hours tag in groups of days, and the removal of the «Μόνο για
πελάτες» tag.

## Context
In the approved mockup the planner takes three things: a vehicle, a handover point (or the
driver's position) and a charge. The slip then lists the stops. The web already sent this as
`POST /api/v1/handover/plan`, but the endpoint did not exist, so every plan ended in the slip's
error state (ADR 0025).

ADR 0026 built the ranking, and its Consequences make the plan a call to it from the point.
ADR 0024 sets a constraint the plan must keep: it ranks AC only, or says there is no DC plan,
and never assumes a power.

The mockup's rows carry three tags: «Ανοιχτό 24/7», «Ωράριο 07:00–23:00» and «Μόνο για
πελάτες». The registry has OCPI `opening_times`: `twentyfourseven`, `regular_hours` per ISO
weekday, and exceptional closings and openings. The rank already reads them to keep or drop a
station for the charging window (ADR 0026), but it did not send them.

## Decision

### The request
`POST /v1/handover/plan` runs under the rate-limit policy `compute`, like the rank. Its body:
- `vehicle_id`;
- the origin, one of two:
  - `point`, a handover point's id: the slug pattern of `/handover/points`, at most 64
    characters;
  - `lat` and `lon`, inside Greece's box, for the driver's own position;
- `soc_from` 0–99 and `soc_to` 1–100, `soc_to` above `soc_from`;
- `radius_km` 1–50, 15 when left out;
- `limit` 1–20, 6 when left out.

The plan has no weights, sockets or access in its body. It weighs time as
`config/ranking.yaml` does and offers public chargers only. Unknown fields are refused with
422, so a client that sends weights learns that the plan does not take them;
`POST /v1/stations/rank` does.

### The answer
The plan is `rank_from` (ADR 0026) with the origin read in the same SQL statement as the rest,
so a plan is still one statement (ADR 0019).
- An unknown vehicle is `404 vehicle_not_found`. The vehicle is checked first, so a request
  with both an unknown vehicle and an unknown point gets that answer.
- An unknown point is `404 point_not_found`.
- A point's origin is its configured coordinate (ADR 0025).

`HandoverPlanOut` is the rank's `RankOut` with two additions:
- `origin.point`: the point's id, or null for coordinates;
- `range_added_km`: the stored energy at the vehicle's average consumption, rounded down, so
  the slip never promises a kilometre the figure does not give. The old repo rounded half up.

Cars without DC figures keep the rank's rule. Their DC plan is `no_port` or `no_curve`, and
only AC options are offered. No power is assumed.

### Each station's week
Each option's station now carries `hours`, the week in the station's own time zone:
- **always:** `twentyfourseven`, or regular periods that cover the whole week. 3,699 of the
  4,345 visible locations: 3,399 say `twentyfourseven` and 300 list seven days of
  00:00–23:59.
- **regular:** the periods, without duplicates, sorted by weekday and then by time. The times
  are given as the registry writes them (`21:59` stays `21:59`). 628 locations.
- **null:** 18 locations. 14 give no hours. 4 have a period that begins where it ends, which
  the registry uses both for a closed day and for a whole day. A day left out of a list of
  hours reads as closed, so a week with one unreadable day is not shown at all.

Exceptional closings and openings are left out of the week. Only the open/closed check of the
charging window uses them. 3 locations have closings and none has openings.

### The slip
- **The rows** come from the answer, in its order:
  - the network's logo, else its name;
  - the station's name, else its network;
  - the city and the driving distance «από το σημείο» or «από εσάς», with a directions link;
  - the tags: «Προτείνουμε» on the first row, the connector (socket, AC or DC, kW), then the
    hours;
  - as the big number, the charge's minutes, as in the mockup.
- **Hours tag:** `weekGroups()` (`apps/web/src/lib/hours.ts`) groups days in a row that keep
  the same periods: «Ωράριο Δευ–Παρ 08:00–21:00 · Σάβ 08:00–20:00».
  - The days are Intl's short names. Closed days are left out.
  - When all seven days keep the same hours the days are dropped, as in the mockup:
    «Ωράριο 06:00–22:00».
  - An always-open station shows «Ανοιχτό 24/7». A null week shows no tag.
- **Line breaks:**
  - A group of days moves to the next line whole, with its «·».
  - A group wider than the line breaks only after a comma between two periods.
  - A period is never split, and neither are the days and their first period.
- **Customers tag:** «Μόνο για πελάτες» is removed. The plan offers public chargers only, so
  the tag could never apply.
- **What the slip does not show:**
  - The rank's explanation. Only the brief's sentence is approved, and the mockup has no place
    for it; the API's text is for MCP and voice.
  - `plans`. The note under the vehicle field already says when a car has no DC (ADR 0024).
- **The note** counts `stations_considered` within the radius and quotes the answer's own VOT.
- **The empty state** names the radius, and below 40 km offers «Ψάξε σε 40 χλμ.».
- **Failures:**
  - `routing_unavailable` says the routing service is not answering.
  - Any other problem code says the server answered with an error.
  - An answer without a problem code (no answer, or a proxy's page) gets the common error,
    since it never reached the API.
  - The page's global retry asks two more times before any of these shows.
- **The search ring:** while a plan is out, the map draws the ring from the point's own
  coordinates, or the driver's, before the first answer.

The copy is in `el.json` and `en.json`, held word for word by `copy.test.ts`.

### Errors
- `404 vehicle_not_found`, `404 point_not_found`, `503 routing_unavailable`, and FastAPI's
  `422 validation_failed`. The validation cases:
  - a point with coordinates, or neither;
  - only one of `lat` and `lon`;
  - a point that is not a slug;
  - `soc_to` not above `soc_from`;
  - an unknown field.
- As in the rank, the problems leave `instance` to the error handler, so behind Caddy it is
  `/api/v1/handover/plan`.

## Consequences
- The planner on the home page now gives live plans. ADR 0025's Consequence that a plan ends in
  its error state no longer holds, and the ring it asked for is drawn from the point.
- ADR 0026 kept two copies of the explanation templates (API and web i18n). There is now one,
  in the API. The web has none until a mockup gives the explanation a place.
- `no_curve` is held by tests only. No vehicle in the catalogue has a DC port without a DC
  curve.
- Known limits, deferred:
  - «20 → 80%» breaks after the arrow at 360 and 320 px.
  - The point's diamond can sit over a map pin.
  - The empty state keeps the whole note.
  - The note says nothing of the detour term; it would go stale if `detour_eur_km` were set.
  - City names are printed as the registry gives them, in mixed case and script.
  - The row has no price yet. The answer carries it, but the mockup's row has no place for it.
- Evidence: `docs/evidence/f4-t4/`.
