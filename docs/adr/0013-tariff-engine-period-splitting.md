# 0013. Tariff engine: period splitting and dimension billing

Status: Accepted. Implemented in Φ2. Amended 25/12/2026: the unit of `TIME` and
`PARKING_TIME`, and the clock on which time-of-day restrictions are read.

## Context
OCPI 2.2.1 says the first tariff element whose restrictions hold applies, but is
silent on what happens when a session's restrictions-matching element changes
partway through (e.g. a cheaper rate after 23:00) — and on whether `step_size`
rounds each such piece or the dimension as a whole.

## Decision
- A session is cut into minute-granular periods for each dimension separately
  (ENERGY, TIME, PARKING_TIME): a new period starts at the first minute a different
  element becomes the active one for that dimension. FLAT has no duration and is
  evaluated once, at `start_at`.
- Energy is spread linearly across a session's minutes and priced per period at that
  period's own rate (ADR 0008 already fixed the step-size side of this).
- `step_size` rounding (ADR 0008) is applied once per dimension, to the *session
  total*, using the step of the element active in the last period — never per period.
  The rounding remainder is added to the last period's priced amount so the
  per-period breakdown still sums to the rounded total.
- `TariffRestrictions` is read only for `start_time`/`end_time` (on the station's
  clock, wrap past midnight, `end_time: "00:00"` meaning end-of-day). The other OCPI restriction
  fields (date range, day of week, min/max kWh/power/current/duration) are accepted
  on the model but not yet evaluated — no tariff in the MYFAH registry snapshot uses
  them, and the golden set (features.md §M1) has no case that needs them.
- The station's clock is its `locations.time_zone`, or Europe/Athens when the registry
  names no zone or one that is not a known IANA zone. `POST /v1/cost/estimate` moves
  `start_at` to that zone before pricing. A time with an offset or `Z` is converted. A
  time without one is taken as the station's wall-clock time, never as the API
  process's. The ranking hands over its arrival time converted the same way. The
  engine compares the wall-clock time of each minute and never an aware `time`. Until
  25/12/2026 the cost API passed the parsed offset on, and the comparison of an aware
  time with the naive restriction times raised `TypeError`. That made the endpoint
  return `500 internal_error` for every tariff with a time-of-day restriction whenever
  `start_at` had an offset (`docs/evidence/f5-tou-500/`). The OpenAPI description of
  `start_at` says how it is read; the request and response shapes did not change.
- `TIME` and `PARKING_TIME` prices are per hour, and their `step_size` counts
  seconds: OCPI 2.2.1's `TariffDimensionType` defines both as "defined in hours,
  `step_size` multiplier: 1 second", as it defines `ENERGY` in kWh with a 1 Wh step.
  A period of *m* minutes costs *m* × 60 × price / 3600, and the step rounds the
  dimension's total in whole seconds. Until 25/12/2026 the engine multiplied minutes
  by the hourly price, so every time-based amount came out 60 times too high
  (`docs/evidence/f5-d1-time-charge/`).

## Consequences
- Golden test: 22:30–23:30 at 20 kW crosses the 23:00 boundary, billing 10 kWh at
  0.40 and 10 kWh at 0.30 (net 7.00 €, 7.42 € with 6% VAT).
- The spec's own worked examples are tests
  (`services/api/tests/domain/test_tariffs_ocpi_examples.py`): tariff_1, 2.00 €/h for
  2.5 h, costs 5.00 € (5.50 € with VAT); tariff_13 bills 150 minutes of charging at
  3.00 €/h and 42 minutes of parking as 45 at 5.00 €/h, 11.25 € (12.75 €).
- Adding a restriction field later (e.g. `min_kwh`) is a change to
  `Restrictions.applies_at`, not to the splitting or rounding logic.
- The brief's day/night case runs through the API too. With `+02:00`, with `Z` in
  winter and in summer, and on stations in Europe/Sofia or with no zone, it gives
  7.42 €. Without the conversion, a `Z` start would give 8.48 €.
- Open: the minutes of a session are walked on the wall clock. A session across a
  clock change is therefore billed as if the changing hour were not skipped or
  repeated. Only a restriction boundary inside that hour (03:00–04:00 local) is
  affected (`docs/evidence/f5-tou-500/`).
