# 0013. Tariff engine: period splitting and dimension billing

Status: Accepted. Implemented in Φ2. Amended 25/12/2026: the unit of `TIME` and
`PARKING_TIME`.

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
- `TariffRestrictions` is read only for `start_time`/`end_time` (Europe/Athens, wrap
  past midnight, `end_time: "00:00"` meaning end-of-day). The other OCPI restriction
  fields (date range, day of week, min/max kWh/power/current/duration) are accepted
  on the model but not yet evaluated — no tariff in the MYFAH registry snapshot uses
  them, and the golden set (features.md §M1) has no case that needs them.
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
