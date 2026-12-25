# A connector with several tariffs: the dearest on top, each tariff once (25/12/2026)

The evidence of decision 1 (`docs/evidence/f5-d1-time-charge/`, "Side finding") showed
two problems with connectors that have more than one tariff:

- `POST /v1/cost/estimate` gave the price of the tariff the feed listed first, and the
  feed changes that order between syncs. DEI Blue connector 7307 went from 17.10 € to
  19.20 € for the same session, with neither tariff changed.
- ZAP Taxi Club lists one tariff twice on all 30 of its connectors. The estimate repeated
  it in `alternatives`, and the handover plan reported `tariffs: 3` for two prices.

The owner approved option A on 25/12/2026 (ADR 0032). It is one commit, `1b5780b`:

- The worker links each tariff once per connector, at positions 0, 1, ... in the order the
  feed first lists them. It counts the repeats it drops in `sync_runs.counts` as
  `tariff_links_duplicates`.
- The estimate puts on top the tariff with the highest `total` for this session, the lower
  `tariff_id` on a tie, and lists the others in `alternatives` from the cheapest. The range
  and the shape of the response are unchanged.

Everything here ran on 25/12/2026 against the dev stack: the API (uvicorn `--reload` on the
working tree) and the worker (`ilektron-worker-1`), on the dev database the collector
feeds from the live MYFAH feed, through Caddy (`:8740/api`). Times in the files are UTC.

## The files

| File | What |
|---|---|
| `live.sh`, `before/`, `after/` | Read-only. The last dynamic sync's link counts, the repeated links in the database, the tariff lists of every visible connector with more than one, 11 estimates (30 kWh in 45 minutes from Monday 28/12 12:00 Athens) and the handover plan from the Athens airport for the Model Y, 20 → 80 %. `live.txt` is the summary; `estimates.json` and `plan.json` hold every request and body |
| `mutate.py`, `mutations.txt` | Seven mutations of the change, run against the cost and swap integration tests |
| `test.txt`, `test-int.txt`, `lint.txt` | `make test`, `make test-int` and `make lint` plus `make api-types-check` on `1b5780b`, all green |

## Before and after on the dev stack

`before/` was taken at 09:04:14Z, with the API and the worker on `bd9b8d6`, after dynamic
sync 906. The API took `1b5780b` at once through `--reload`. The worker runs without
reload and was restarted at 09:12:04Z. `after/` was taken at 09:18:02Z, after dynamic sync
911 (09:17:04Z), the first with the new worker code. Its `live.txt` says the API ran the
new router.

### The database

| | Before (sync 906) | After (sync 911) |
|---|---:|---:|
| Links written by the last sync | 9,306 | 9,276 |
| Links added / removed by it | 532 / 532 | 439 / 469 |
| `tariff_links_duplicates` | not counted | 30 |
| Connectors that link one tariff at two positions | 30 | 0 |
| Extra links | 30 | 0 |

Sync 911 removed 30 more links than it added: the 30 repeats that earlier syncs had
written. The ZAP Taxi Club lists went from `{90,89,90}`, `{89,90,90}` and `{90,90,89}`
(30 connectors) to `{90,89}` and `{89,90}` (30 connectors). The other operators keep two
links each.

The order still changes between syncs, as before: connector 6230 went from `{32,87}` to
`{87,32}`, and EVZIIIN's connector 9525 from `{26,27}` to `{27,26}`. Under the old router
both would have changed their price. Under the new one only the tariffs decide it.

### The estimates

30 kWh in 45 minutes from 28/12 12:00 Athens. "Top" is the response's own `tariff_id` and
`total`; the range is `range_total`.

| Connector | Operator | Links before → after | Top before | Top after | Alternatives after | Range |
|---:|---|---|---|---|---|---|
| 72 | DEI Blue | {2,3} → {2,3} | 2: 19.20 | 2: 19.20 | 3: 17.10 | 17.10–19.20 |
| 145 | DEI Blue | {3,2} → {3,2} | 3: 17.10 | 2: 19.20 | 3: 17.10 | 17.10–19.20 |
| 6229 | DEI Blue | {87,32} → {87,32} | 87: 18.90 | 87: 18.90 | 32: 16.80 | 16.80–18.90 |
| 6230 | DEI Blue | {32,87} → {87,32} | 32: 16.80 | 87: 18.90 | 32: 16.80 | 16.80–18.90 |
| 6530 | ZAP Taxi Club | {90,89,90} → {90,89} | 90: 16.50 | 90: 16.50 | 89: 15.90 | 15.90–16.50 |
| 6532 | ZAP Taxi Club | {89,90,90} → {90,89} | 89: 15.90 | 90: 16.50 | 89: 15.90 | 15.90–16.50 |
| 6539 | ZAP Taxi Club | {90,90,89} → {90,89} | 90: 16.50 | 90: 16.50 | 89: 15.90 | 15.90–16.50 |
| 4671 | PlugQ Roaming | {37,36} → {37,36} | 37: 15.90 | 37: 15.90 | 36: 13.04 | 13.04–15.90 |
| 4717 | PlugQ Roaming | {36,37} → {36,37} | 36: 13.04 | 37: 15.90 | 36: 13.04 | 13.04–15.90 |
| 9525 | EVZIIIN | {26,27} → {27,26} | 26: 13.50 | 27: 15.00 | 26: 13.50 | 13.50–15.00 |
| 1 | DEI Blue | {1} → {1} | 1: 13.50 | 1: 13.50 | none | none |

All 22 estimates answered 200. Before the change, connectors with the same tariffs gave two
prices, depending on the order: 72 and 145, 6229 and 6230, 4671 and 4717, and the three
ZAP connectors. After it, each pair gives one price, the dearest, and the range is the
same as before on every connector. Before the change, tariff 90 came twice in the
`alternatives` of 6532, and in 6530 and 6539 both on top and among the `alternatives`.
After it, each tariff comes once. Connector 1, with one tariff, is unchanged.

### The handover plan

From the Athens airport, Model Y, 20 → 80 %, 20 options. Two options are on connectors
with more than one tariff, before and after (`plan.json`):

| Option | Before | After |
|---|---|---|
| #1 AIA HUB, connector 8258 | 26.50–27.50 €, `tariffs: 3`, 3 links to 2 tariffs | 26.50–27.50 €, `tariffs: 2`, 2 links to 2 tariffs |
| #16 Sklavenitis Rafina | connector 7462, 28.50–32.00 €, `tariffs: 2` | connector 7461, 28.50–32.00 €, `tariffs: 2` |

The ranking already took the dearest price. Both plans have the same 20 stations in the
same order at the same prices; only the count at AIA HUB changed. At four stations (#3,
#5, #8 and #16) the plan chose another connector of the same station: a plan prices a
session that starts when it is asked, 14 minutes apart, and a status can change between
the runs.

## The tests

The new and changed integration tests, with their failures before the change:

- `services/api/tests/test_cost_integration.py`:
  - `test_dual_tariff_connector_returns_the_dearest_with_a_range_and_the_other` runs with
    the dear tariff at position 0 and at position 1. The old code passed only with it at 0.
  - `test_alternatives_run_from_the_cheapest`: three tariffs.
  - `test_equal_totals_put_the_lower_tariff_id_on_top`: the lower id at position 1.
  - `test_the_dearest_is_the_dearest_for_this_session`: a start fee makes one tariff the
    dearer one at 10 kWh and the cheaper one at 40 kWh.
- `services/worker/tests/test_swap_integration.py`:
  - `test_a_tariff_listed_twice_on_a_connector_is_linked_once`.
  - `test_a_link_repeated_by_an_earlier_sync_goes_at_the_next`: the old shape in the
    database, and the next swap removes it.
  - The two swap tests on the cut and the full files of 17/12 now count different tariffs
    per connector, and check that `tariff_links_duplicates` equals the repeats in the file:
    8 in the cut fixture, 30 in the full file.

`mutations.txt`: the baseline is 40 passed, and each of the seven mutations makes at
least one test fail. Two of them restore the code before the change, in the router and in
the worker. After every file was restored, 40 passed again.

`test.txt`: 590 unit tests and 304 web tests passed. `test-int.txt`: 357 integration tests
passed. `lint.txt`: ruff, mypy and tsc, then `make api-types-check`. The regenerated OpenAPI
changes only the description of `CostEstimateOut`. CI passed on `1b5780b` (run
51760922927).

## Not proven here

- Which tariff applies on DEI Blue, PlugQ Roaming and ZAP Taxi Club. The data does not say,
  so the response gives the dearest with the range, and the UI shows the range with the
  N3 note. Decision 12 (`docs/data/tariff-validation.md`) may answer it.
- A `total` without stated VAT is the net price. On EVZIIIN's connector 9525, tariff 26
  states no VAT, and its 13.50 € is compared as it is with the 15.00 € of tariff 27, which
  states it. This is the ranking's rule too (ADR 0026), and `vat_declared` says it.
- None of the ten tariffs on connectors with more than one link has a start fee
  (`FLAT`): all price energy, and tariff 37 also parking. So the session deciding which
  tariff is the dearer one is shown only by the test.
- The DST change of 28/3/2027 is not covered. The engine walks the session's minutes on the
  station's clock, and that is a separate finding.

## Rerun

```sh
make dev                                         # API on the working tree; restart the worker after a change
docs/evidence/f5-multi-tariff/live.sh after      # after a dynamic sync with the worker's code
uv run python docs/evidence/f5-multi-tariff/mutate.py > docs/evidence/f5-multi-tariff/mutations.txt
PYTEST_ADDOPTS=--tb=short make --no-print-directory lint test test-int
make api-types-check
```
