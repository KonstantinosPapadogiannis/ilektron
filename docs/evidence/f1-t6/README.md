# Φ1-T6 evidence: brand resolution + `/stations/geo`

- `pytest-worker-full.txt` — `services/worker/tests/` (118 passed), including the new
  `test_brands.py` (14 tests) and the brand-resolution cases added to
  `test_swap_integration.py` (4 tests against the real `ilektron_test` schema).
- `pytest-api-full.txt` — `services/api/tests/` (31 passed), including the new
  `test_stations_geo.py` (7 unit tests) and the `/stations/geo` + brand cases added to
  `test_stations_integration.py` (7 tests against the real schema).
- `lint-typecheck.txt` — `ruff check .`, `ruff format --check .`, `mypy` on the whole
  repo: all clean.
- `openapi.json` — live schema from `create_app().openapi()`; confirms `/v1/stations/geo`
  is registered ahead of `/v1/stations/{station_id}` (GeoJSON `FeatureCollection`
  response, `bbox` query param).
- `brands-yaml-summary.txt` — `config/brands.yaml` loads to 44 rules (42 real brands, 2
  `unnamed` documentation-only entries, 2 `individual` N6 entries), confirmed via
  `load_brand_rules()` against the actual file.

## What changed

**Brand resolution (ADR 0012, plan §1.1, decision N6).** `services/worker/ilektron_worker/brands.py`
loads `config/brands.yaml`; `swap.py`'s `_apply_static` now resolves each location's
`(party_id, operator.name, suboperator.name)` to a brand slug via `resolve_brand()`,
upserts the `brands` table, and sets `locations.brand_id` — all inside the existing
staged-swap transaction. `unnamed` rules (operators the feed names with no
`operator.name`) are resolved but never become a `brands` row or a `brand_id`, since
`brands.display_name` is `NOT NULL` and ADR 0012 forbids inventing a name. `brand_rules`
is threaded through `sync_feed`, the scheduler jobs in `main.py`, `sync_once.py` and
`collector/__main__.py`, each loading `config/brands.yaml` the same way they already
load `config/exclusions.yaml`. No API change was needed: `/v1/stations`'s existing
`LEFT JOIN brands b ON b.id = l.brand_id` already surfaces the real name once
`brand_id` is populated.

**`GET /api/v1/stations/geo`** (`services/api/ilektron_api/stations/router.py`), pulled
forward from its listed Φ3 slot into this task per the session's explicit scope. Returns
a GeoJSON `FeatureCollection` over the same `locations`/`_STATION_JOINS` visibility rule
as `/stations` (published, not test, not removed, at least one live EVSE), but with only
`id`, `name`, `brand`, `lat`/`lon` per feature — no EVSE/connector/tariff payload. Takes
an optional `bbox=minLon,minLat,maxLon,maxLat` filter (`ST_MakeEnvelope` against the
GiST index on `locations.geom`) and returns a strong `ETag` (SHA-256 of every
`id:last_updated` pair in the response), honouring `If-None-Match` with a `304`.

## Verified claims

- A location whose `(party_id, operator.name, suboperator.name)` matches a
  `brands.yaml` rule gets the right `brand_id`/`display_name`, surfaced through
  `/v1/stations` unchanged (`test_brand_resolution_against_the_repo_rules`,
  `test_station_with_a_brand_shows_its_display_name`).
- An operator `brands.yaml` doesn't mention keeps `brand_id = NULL` /
  `brand: null` — never a guess from the raw operator name
  (`test_brand_resolution_is_a_noop_without_rules`,
  `test_station_without_a_brand_shows_null_not_the_operator_name`).
- An individual operator (decision N6) still becomes a real `brands` row, showing
  the exact N6 wording (`test_an_individual_operator_name_is_still_a_real_brand_row`).
- Merged aliases (Protergia/Protergia Roaming/Chargespot, Joltie/Joltie Greece, DALAST
  variants) resolve to one brand each (`test_brands.py::test_the_repo_file_merges_the_known_brand_aliases`).
- `/stations/geo` returns a compact feature per station with no evse/connector payload,
  filters by `bbox`, rejects a malformed one with `400 invalid_bbox`, and its `ETag`
  matches on an unchanged body and changes the moment a station is added
  (`test_geo_returns_a_compact_feature_per_station`, `test_geo_bbox_filters_out_stations_outside_it`,
  `test_geo_rejects_a_malformed_bbox`, `test_geo_etag_matches_on_an_unchanged_body`,
  `test_geo_etag_changes_when_a_station_is_added`).
