# 0013. Tariff engine: period splitting and dimension billing

Status: Accepted. Implemented in Φ2.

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

## Consequences
- Golden test: 22:30–23:30 at 20 kW crosses the 23:00 boundary, billing 10 kWh at
  0.40 and 10 kWh at 0.30 (net 7.00 €, 7.42 € with 6% VAT).
- Adding a restriction field later (e.g. `min_kwh`) is a change to
  `Restrictions.applies_at`, not to the splitting or rounding logic.
