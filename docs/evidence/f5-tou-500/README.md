# The 500 of `POST /v1/cost/estimate` on day/night tariffs (25/12/2026)

While walking through the open decisions of the Φ5-T1 mockup, `POST /v1/cost/estimate`
turned out to fail with `500 internal_error` for any tariff with a time-of-day
restriction, as soon as `start_at` carried an offset or `Z`. The owner approved the fix
on 25/12/2026, together with decision 2. It is one commit, `7b57403`.

## The cause

1. Pydantic parses `"2026-12-17T22:30:00+02:00"` into a datetime with a fixed offset.
   The router passed it to the engine as it was (`cost/router.py:82` before the fix).
2. The engine took the time of day of each minute with `timetz()`
   (`engine.py:84`, `:91` and, for `FLAT`, `:283` before the fix). With a fixed offset,
   that is an aware `time`.
3. `Restrictions.applies_at` compared it with the naive times of `start_time` and
   `end_time`. Python refuses that comparison with
   `TypeError: can't compare offset-naive and offset-aware times`.
4. The generic handler (`errors.py:63`) turned the exception into `500 internal_error`.

A naive `start_at` worked, and so did the ranking. The ranking passes a time in a
`ZoneInfo` zone, and a `time` whose `tzinfo` is a `ZoneInfo` counts as naive, because
`ZoneInfo.utcoffset(None)` is `None`. Tariffs without restrictions were never affected:
`applies_at` returns before it compares anything.

The live registry has no tariff with a time-of-day restriction today. All 122 tariffs
whose elements carry a `restrictions` key have it as `null`, so no real connector
returned 500. The first day/night tariff in the feed would have done so.

## The fix

- The router reads `locations.time_zone` together with the tariffs, in the same single
  statement (ADR 0019). It moves `start_at` to that zone with `zone_of`, the function
  the ranking already uses. A station that names no zone, or a name that is not a known
  IANA zone, falls back to Europe/Athens. The registry gives Europe/Athens to 3,376
  locations and Europe/Sofia, which follows the same rules, to 1,044.
- A `start_at` with an offset is converted (`astimezone`). A naive one is taken as the
  station's wall-clock time (`replace(tzinfo=zone)`), which is what it already meant
  before the fix. `astimezone` would read a naive time in the zone of the API process:
  UTC in the container, EET on the development machine.
- The engine compares `.time()`, whatever kind of `tzinfo` it receives.
- The OpenAPI description of `start_at` says how the field is read. Its type is
  unchanged, so `schema.d.ts` gains one comment line and no type changes. The request
  and response shapes are the same, so this goes in ADR 0013 rather than a new ADR.

## The files

| File | What |
|---|---|
| `api.py`, `before/tou.*`, `after/tou.*` | The brief's day/night tariff (features.md §M1: 0.40 €/kWh 07:00–23:00, 0.30 €/kWh 23:00–07:00, VAT 6 %; 20 kWh over 60 minutes from 22:30 local, 7.42 €) through the API over real HTTP. The tariff never enters the dev database `ilektron`. The script recreates its own `ilektron_tou_test` on the stack's Postgres, migrates it with the real Alembic scripts, seeds the tariff on five stations (Europe/Athens, Europe/Sofia, `NULL`, an unknown name, Europe/London), and serves `create_app`, the factory the dev container runs, with uvicorn on a free local port. Eight requests. The unhandled-error log is caught to name the exception behind each 500, without the traceback |
| `live.sh`, `before/live.*`, `after/live.*` | The dev API itself (container `ilektron-api-1`, uvicorn `--reload` on the working tree, the dev database) through Caddy `:8740/api`. Four real single-tariff connectors, each with `+02:00` and `Z`, 20 kWh, 60 minutes and 15 minutes parked. Read-only. The file first shows which code the container runs, and the last dynamic sync |
| `mutate.py`, `mutations.txt` | Each part of the fix undone on its own, with the tests run against it |
| `test.txt`, `test-int.txt`, `lint.txt` | `make test`, `make test-int` and `make lint` with `PYTEST_ADDOPTS=--tb=short`, on the tree committed as `7b57403` |

The two "before" runs used the code of `66a73e5`, with the new tests already written
(the tests do not touch the app). The "after" runs used `7b57403`. Times in the files
are UTC.

## Before and after, the day/night tariff (`api.py`)

| Station zone | `start_at` | Before | After | Expected |
|---|---|---|---|---:|
| Europe/Athens | `2026-12-17T22:30:00+02:00` | 500 | 7.42 | 7.42 |
| Europe/Athens | `2026-12-17T20:30:00Z` | 500 | 7.42 | 7.42 |
| Europe/Athens | `2027-07-15T19:30:00Z` (summer, UTC+3) | 500 | 7.42 | 7.42 |
| Europe/Athens | `2026-12-17T22:30:00` (naive) | 7.42 | 7.42 | 7.42 |
| Europe/Sofia | `2026-12-17T20:30:00Z` | 500 | 7.42 | 7.42 |
| `NULL` | `2026-12-17T20:30:00Z` | 500 | 7.42 | 7.42 |
| `Mars/Olympus` | `2026-12-17T20:30:00Z` | 500 | 7.42 | 7.42 |
| Europe/London | `2026-12-17T20:30:00Z` | 500 | 8.48 | 8.48 |

Every 500 was `application/problem+json` with `code: internal_error`, and the log named
`TypeError: can't compare offset-naive and offset-aware times`. The London row is there
to show that the station's own zone is used, not a fixed Athens one: 20:30Z is 20:30 in
London in December, so the whole hour falls in the day rate. Read without the
conversion, the `Z` rows would also give 8.48 €.

## The dev API on real connectors (`live.sh`)

| Connector | What its tariff prices | Zone | Net | Total |
|---:|---|---|---:|---:|
| 1 | ENERGY | Europe/Athens | 8.49 | 9.00 |
| 1753 | ENERGY, TIME, PARKING_TIME, FLAT | Europe/Sofia | 10.80 | 11.45 |
| 2773 | ENERGY, FLAT | Europe/Athens | 9.54 | 9.54 |
| 2768 | FLAT, TIME | Europe/Athens | 3.55 | 3.55 |

All 8 requests answered HTTP 200 both times, and the bodies are identical before
(08:33:19Z) and after (08:36:03Z). Both runs saw the same last dynamic sync, 899 at 08:31:28Z. Before,
the container reported `converts start_at to the station zone: False` and
`compares .timetz(): True`; after, `True` and `False`. None of these tariffs has a
restriction, so the change of zone could not change their price, and it did not.

## Mutations (`mutations.txt`)

All five mutations are caught. The baseline and the restored tree give 33 passed.

| Mutation | Caught by |
|---|---|
| The router passes `start_at` on unconverted | 5 API tests: `Z` in winter and summer, Sofia, `NULL`, the unknown zone |
| The router always uses Athens | The London test |
| A naive `start_at` goes through `astimezone` | The naive London test. On this EET machine the naive Athens test passes either way, and in the UTC container the London one would; the pair catches it wherever the tests run |
| The periods still compare `timetz()` | The 2 engine tests with a fixed offset |
| `FLAT` still compares `timetz()` | The same 2: `_active_element` checks the restrictions of every element before it looks at the component type |

The engine mutations pass the API tests, because the router now hands the engine a
`ZoneInfo` time. That is why the engine has its own tests with a fixed offset.

## The suites

`make test`: 590 Python unit tests (588 before, plus the 2 engine tests) and 304 web
tests. `make test-int`: 351 (342 before, plus 9 API tests). `make lint`: ruff, format,
mypy and tsc clean. The ranking tests are in both runs and pass unchanged.

## Not changed

- `minutes=0` still gives 0.00 € (connector 7296). It waits for the owner's decision.
- The two throwaway stores stay: the database `ilektron_tou_test` on the stack's
  Postgres, as `ilektron_test` does after the tests, and Redis database 14, where the
  rate limiter's keys expire. `api.py` recreates the database on every run.

## Open: a session across a clock change

The plan's table of edge cases (`docs/plan/2026-12-16-ilektron-plan.md:1164`) asks for
correct charging on clock-change days, and no test covers it yet. With a `ZoneInfo`
start, Python's `start_at + timedelta(minutes=…)` adds to the wall-clock time, not to
the elapsed time.

On 28/3/2027, a 60-minute session from 02:30 Athens really ends at 04:30 EEST. The
engine walks 02:30 to 03:29 instead. With a tariff boundary at 04:00 (0.30 €/kWh before,
0.40 € after), it bills the whole hour at night (6.00 € net) instead of 30 minutes at
each rate (7.00 €).

Only a boundary inside the hour that changes (03:00–04:00 local) is affected. The
brief's 23:00/07:00 tariff is not. The ranking has behaved this way since it was built
(`e187dbe`, ADR 0026), and so did a naive start in the cost API before the fix. So this
is not a regression of this fix. Walking the minutes in UTC and converting each to the
station's zone would fix it. That is outside the approved fix and goes to the owner as
a separate decision.
