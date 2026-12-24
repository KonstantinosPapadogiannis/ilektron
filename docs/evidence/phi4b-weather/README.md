# Φ4β-T1 · M19 weather, backend (ADR 0029)

No UI in this task. Band limits ≤ 5 °C / ≥ 35 °C are **pending** approval with the T2 mockup.

| Check | Where | Result |
|---|---|---|
| RED first | domain/weather, weather/ tests failed on import; 7 plan/fit tests failed on the missing `weather` | then GREEN |
| Unit: rounding, Expires, 304 + If-Modified-Since, User-Agent, 429/403/5xx/timeout, step choice, band limits | `services/api/tests/weather/`, `tests/domain/test_weather_advice.py` | 41 passed |
| Contract: stored real `compact` (2026-12-24, Athens 37.98/23.73) | `tests/fixtures/met/compact-athens.json`, `test_contract_stored_compact_response`; headers in `live-1-headers.txt` | passed |
| Integration: plan/fit carry `weather`, figures unchanged with/without it, unavailable without a forecast, origin when no option, no weather when the fit fits | `test_rank_integration.py`, `test_fit_integration.py` | passed |
| `make lint` | `lint.txt` | clean |
| `make test` | `test.txt` | 529 unit, 276 web |
| `make test-int` | `test-int.txt` | 342 integration |
| Live against MET | `live.sh` → `live.txt`, `plan-*.json`, `fit-1.json` | 200s; rerun served from Redis with no request |

## Live requests to MET on 2026-12-24
Four in all: the curl for the contract fixture; two from the dev home page left open in a
browser (Heraklion and the Athens airport area, at 17:50Z); one from `live.sh` (the fit's first
stop, 38.66/23.07). The second `live.sh` run sent none: the stop's entry kept
`checked_at 17:53:24Z`. MET's `Expires` was 13–30 minutes ahead each time, so the 3-hour lock
is what holds requests back. A live 304 cannot be shown without repeating a request inside 3
hours, which the terms forbid; the 304 path is covered by unit tests.

## Rerun
```
PYTEST_ADDOPTS=--tb=short make --no-print-directory lint test test-int
docs/evidence/phi4b-weather/live.sh   # sends at most 2 requests to MET, none within 3 h of a run
```
