# Φ2-T1 evidence: M1 OCPI tariff engine + `POST /v1/cost/estimate`

- `pytest-api-full.txt` — `services/api/tests/` (49 passed, 2 pre-existing failures
  unrelated to this task — see "Known pre-existing failures" below), including the new
  `tests/domain/test_tariffs_golden.py` (13 tests: the 8 golden cases from
  features.md §M1 plus 3 property tests), `tests/domain/test_restrictions.py`
  (5 unit tests on `Restrictions.applies_at`), and `tests/test_cost_integration.py`
  (2 tests against the real `ilektron_test` schema).
- `lint-typecheck.txt` — `ruff check .`, `ruff format --check .` on the whole repo, and
  `mypy` on `ilektron_api/domain` and `ilektron_api/cost`: all clean.
- `openapi.json` — live schema from `create_app().openapi()`; confirms
  `POST /v1/cost/estimate` is registered with `CostEstimateRequest`/`CostEstimateOut`.

## Known pre-existing failures (not from this task)

`test_stale_operator_masks_status_as_unknown` and
`test_available_filter_excludes_stale_operators` already fail on `main` at `13cb560`,
before any Φ2 file was touched (confirmed by stashing this work and re-running just
those two tests). Both compare against the N1 staleness window relative to
`datetime.now()`, so they are time-sensitive and unrelated to the tariff engine.

## What changed

**M1 tariff engine (plan §Φ2, features.md §M1, ADR 0008, ADR 0013).**
`services/api/ilektron_api/domain/tariffs/` is new: `restrictions.py`
(`Restrictions.applies_at`, OCPI `start_time`/`end_time` with wrap-past-midnight and
`end_time: "00:00"` meaning end of day), `vat.py` (`normalize_vat` treats `"6.0"` and
`"6"` as equal; `is_high_vat_energy` flags 24% VAT only on `ENERGY`), `model.py`
(`SessionInput`/`SessionEstimate`/`ComponentAmount`), and `engine.py`
(`estimate_session_cost`). The engine cuts a session into minute-granular periods per
dimension wherever the active tariff element changes (ADR 0013), apportions
kWh/minutes linearly across periods, and applies `step_size` rounding once per
dimension to the session total using the last active element's step (ADR 0008),
folding the rounding remainder into the last period's amount so the breakdown still
sums exactly to the rounded total. Money stays `Decimal` throughout; only the final
total gets `ROUND_HALF_UP` to 2 decimals.

**`POST /api/v1/cost/estimate`** (`services/api/ilektron_api/cost/`). Looks up the
first tariff on a connector (`connector_tariffs` ordered by `position`), runs it
through the engine, and returns net/VAT/total plus a per-component breakdown. Unknown
or removed connector → `404 tariff_not_found` (problem+json, matching the
`stations` router's convention).

**ADR 0013** (new) documents the period-splitting and dimension-billing decision that
ADR 0008 didn't cover on its own.

**`docs/data/tariff-validation.md`** (new) checks the computation mechanism
(restrictions, step_size rounding, VAT per component, final rounding) against real
`tariffs.elements` rows already in the database (from ΜΥΦΑΗ, collected 2026-12-17) —
it explicitly does **not** claim the amounts were checked against any official
provider pricing page, since none was visited. A real visit to DEI Blue/ERMIS-nrg/
Protergia's own pricing pages is still needed before prices are shown publicly in the
demo; the plan's fallback (show the ΜΥΦΑΗ-declared price, or hide it) applies if a
discrepancy turns up.

## Verified claims

- A flat-rate session rounds VAT-inclusive totals correctly, including VAT written as
  `"6"` vs `"6.0"` and a missing VAT producing `vat_declared=False`
  (`test_flat_rate_30kwh_with_6pct_vat`, `test_vat_6_point_0_matches_vat_6`,
  `test_empty_vat_gives_net_amount_and_not_declared_flag`).
- `step_size` rounds the session's energy total up using the step of the tariff
  element active for the last period, not per-period
  (`test_step_size_rounds_energy_up_to_the_wh_step`).
- A session crossing a time-of-use boundary (22:30–23:30 across a 23:00 rate change)
  splits and bills each slice at its own rate
  (`test_time_of_use_splits_the_session_at_the_tariff_change`).
- 24% VAT flags a data-quality issue only on `ENERGY`, never on `PARKING_TIME`/`TIME`/
  `FLAT`, where it is a legal rate
  (`test_energy_24pct_vat_raises_a_quality_flag`,
  `test_parking_time_24pct_vat_raises_no_quality_flag`).
- `end_time: "00:00"` means end-of-day, not a zero-length restriction window
  (`test_end_time_midnight_means_end_of_day_not_zero_minutes`,
  `test_restrictions.py`).
- The total is monotonic in energy, never negative, and the component breakdown always
  sums exactly to the net amount (property tests in `test_tariffs_golden.py`).
- `POST /v1/cost/estimate` returns the golden amount for a real connector/tariff seeded
  against the schema, and 404s with `tariff_not_found` for an unknown connector
  (`test_cost_integration.py`).
