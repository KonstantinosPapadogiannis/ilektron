# Φ2-T2 evidence: `min_price`/`max_price` caps and the DEI Blue dual-tariff range

Continues Φ2-T1 (`4e4f565`, `docs/evidence/f2-t1/`): the M1 engine and
`POST /v1/cost/estimate` were in place but did not apply `min_price`/`max_price`
caps, and the router picked a connector's first tariff by `connector_tariffs.position`
without surfacing the DEI Blue dual-tariff case (683 connectors, decision N3).

- `pytest-api-full.txt` — `services/api/tests/`: 56 passed, 2 pre-existing failures
  (unrelated — see below), including 8 new unit tests in
  `tests/domain/test_tariffs_golden.py` (min/max price caps, both bases) and 2 new
  integration tests in `tests/test_cost_integration.py` (dual-tariff range, single-
  tariff response unchanged).
- `lint-typecheck.txt` — `ruff check`, `ruff format --check` on the whole repo, `mypy`
  on `ilektron_api/domain` and `ilektron_api/cost`: all clean.
- `openapi.json` — live schema; confirms `CostEstimateOut`'s new
  `multiple_tariffs`/`range_net`/`range_total`/`alternatives` fields and the new
  `CostEstimateAlternative` model are registered.

## Known pre-existing failures (not from this task)

`test_stale_operator_masks_status_as_unknown` and
`test_available_filter_excludes_stale_operators` fail for the same reason recorded in
`docs/evidence/f2-t1/README.md`: they compare against the N1 staleness window relative
to `datetime.now()`, so they drift as time passes and are unrelated to this task.

## What changed

**`min_price`/`max_price` caps (ADR 0014, new).** OCPI 2.2.1 defines these as fields
on the `Tariff` object itself (`Price{excl_vat, incl_vat}`), not on the FLAT
component — confirmed against the upstream `mod_tariffs.asciidoc` spec and its worked
examples (`tariff_12_025kwh_min_price.json`, `tariff_6_025kwh_start_max_price.json`),
since no local OCPI spec copy exists in this project. `engine.py` reads them from
`tariff["min_price"]`/`tariff["max_price"]` and applies two independent clamps after
the breakdown is summed:

- `excl_vat`: clamps the net total, scaling every breakdown component's amount
  (and its VAT) proportionally so the breakdown still sums to the capped net. The one
  case the ratio can't express — a raw net of exactly 0 floored by `min_price` — adds
  a single `CAP` breakdown line with no VAT basis instead.
- `incl_vat`: clamps the VAT-inclusive `total` independently, *after* the `excl_vat`
  clamp — per spec the two bases can bind at different points because of how VAT is
  split across components, so this never rewrites `net`/`vat`/the breakdown. `total`
  can therefore legitimately differ from `net + vat` when an `incl_vat` cap is active.

`SessionEstimate` gained `price_capped: bool` so a caller can tell a cap fired without
diffing amounts itself.

**DEI Blue dual-tariff range (decision N3).** `connector_tariffs` has no "active"
flag — a connector with more than one row (e.g. DEI Blue, which does not distinguish
which of its two tariffs on a connector actually applies) previously had its extra
tariffs silently ignored; `cost/router.py` priced only `position 0`. The router now
fetches every current tariff on the connector, prices each one through the engine, and
adds `multiple_tariffs`, `range_net`, `range_total` (both "from-to" tuples across every
tariff's result) and `alternatives` (each other tariff's own full estimate) to
`CostEstimateOut`. A connector with exactly one tariff keeps the old response shape
(`multiple_tariffs=False`, no range, empty `alternatives`) — no client depending only
on `net`/`total`/`breakdown` is affected.

**`min_price`/`max_price` are read from `tariffs.raw`, not a new column.** The
`tariffs` table has no `min_price`/`max_price` columns; `raw` already holds the full
OCPI tariff object as collected (`services/worker/ilektron_worker/ocpi/models.py`'s
`Tariff._raw`), so the router reads `raw["min_price"]`/`raw["max_price"]` when present
instead of migrating the schema for fields the ΜΥΦΑΗ registry snapshot does not
currently populate (checked: no row's `raw` has either key as of 2026-12-17 — see
`docs/data/tariff-validation.md`). No migration was needed.

## Verified claims

- A tariff with `min_price.excl_vat` floors a small session's net total up to that
  floor and scales the breakdown proportionally
  (`test_min_price_excl_vat_raises_a_small_session_to_the_floor`,
  `test_total_equals_sum_of_component_breakdowns`-style assertion inline).
- A zero-net session floored by `min_price.excl_vat` adds a `CAP` line instead of
  dividing by zero (`test_min_price_excl_vat_with_a_zero_raw_net_adds_a_cap_line`).
- A session already above the floor is untouched
  (`test_min_price_leaves_a_session_already_above_the_floor_untouched`).
- `max_price.excl_vat` caps a large multi-component session and the breakdown still
  sums to the capped net (`test_max_price_excl_vat_caps_a_large_session_and_scales_the_breakdown`).
- `min_price.incl_vat` binds independently of any `excl_vat` floor
  (`test_min_price_incl_vat_binds_independently_of_the_excl_vat_floor`).
- A connector with two current tariffs returns a correct net/total range and one
  `alternatives` entry; a single-tariff connector's response is unchanged
  (`test_dual_tariff_connector_returns_a_range_and_alternatives`,
  `test_single_tariff_connector_has_no_range`, `services/api/tests/test_cost_integration.py`).

## Not done / follow-up

- No real `min_price`/`max_price` data exists in the registry today — these tests are
  the only evidence the mechanism works; a real DEI Blue/other operator tariff that
  declares either field has not been observed and would need the same
  `docs/data/tariff-validation.md`-style check before trusting it in a demo.
- The official price-list cross-check for Φ2 (DEI Blue, ERMIS/nrg, Protergia) is still
  outstanding, as already noted in `docs/data/tariff-validation.md` from Φ2-T1.
