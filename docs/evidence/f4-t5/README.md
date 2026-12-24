# Φ4-T5: the route fit (POST /v1/itineraries/fit, M3, ADR 0028)

The endpoint answers whether a vehicle reaches a destination on its charge. If it does not, it
lists stops along a 3 km corridor (AFIR), ranked by M2. A route that needs a ferry ends at the
port, with a note. The endpoint has no UI yet: a screen needs an approved mockup first.

Run on 24/12/2026 against the dev stack: the API, OSRM v26.6.1 (`make routing`) and the dev
database. The live checks go through Caddy (`:8740/api`).

## The files
- `red.txt`: the new unit tests against HEAD 6bd8f46, the code before T5, in a scratch
  worktree. The domain module is missing, 8 roads tests fail and 5 config tests fail.
- `lint.txt`, `test.txt`, `test-int.txt`: `make lint`, `make test` (488 unit and 276 web) and
  `make test-int` (336), all green.
- `live.sh` writes `live.txt` and the `fit-*.json` bodies:
  0. the OSRM steps from Piraeus to Heraklion: one step with `mode: "ferry"`, 328 km;
  1. Model Y, Syntagma → Thessaloniki, 90 %: 95.984 kWh needed, 60 available. Six stops
     around Almyros come first, and the rest of the route fits after each of the first five;
  2. Model Y, Piraeus → Heraklion, 80 %: the fit ends at the port, with `ferry` and the note;
  3. Model Y, Syntagma → the airport, 40 %: fits, arriving at 31.0 %;
  4. B 250 e (no DC figures), 100 %: AC stops only. No single stop is enough, so every stop
     says `then_fits: false` (a limit in ADR 0028);
  5. section 1 five times: 0.20–0.26 s;
  6. the problems: 404, `soc_at_floor` and two 422 validation answers;
  7. OSRM stopped gives 503 `routing_unavailable`; started again, it answers 200.

## Rerun
```sh
make routing && make dev            # in another terminal
docs/evidence/f4-t5/live.sh
PYTEST_ADDOPTS=--tb=short make --no-print-directory lint test test-int
```
