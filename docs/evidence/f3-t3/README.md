# Φ3-T3 evidence: the N1 tests no longer depend on the wall clock

`test_stale_operator_masks_status_as_unknown` and
`test_available_filter_excludes_stale_operators` failed whenever the suite ran outside
07:00–23:00 Europe/Athens (noted in `../f3-t1/`).

## Cause

`is_stale()` in `packages/py-common` was already pure: it takes `now` as an argument and
its unit tests cover both edges of the window. The wall-clock read was in the API: three
handlers in `services/api/ilektron_api/stations/router.py` (`GET /stations`,
`/stations/summary`, `/stations/{id}`) called `datetime.now(UTC)` themselves, so the
integration tests could not choose the hour.

## Fix

- `services/api/ilektron_api/clock.py`: `get_now()` (async, returns aware UTC) and
  `Now = Annotated[datetime, Depends(get_now)]`. The three handlers take `now: Now`.
  `datetime.now` no longer appears anywhere else in the API package.
- `test_stations_integration.py` pins the clock with
  `app.dependency_overrides[get_now]` through a `FrozenClock` fixture: `DAY` (12:00
  Athens, the default) and `NIGHT` (23:30 Athens). Seeds are relative to those instants,
  not to the real time.
- New tests for the other side of the window: a quiet operator keeps its real status at
  night (`/stations/{id}`), the "available" filter keeps it at night (`/stations`), and
  `/stations/summary` counts it as `UNKNOWN` by day and `AVAILABLE` at night
  (parametrised over both).
- `test_clock.py`: the real clock is timezone-aware UTC (`is_stale()` rejects naive
  datetimes).

The dependency takes no request parameters, so the OpenAPI document and the generated
web types are unchanged (`test_openapi_snapshot` and `api-types-check` pass).

## Files

- `night-before.txt`: the bug replayed on the old code (HEAD acd2b7b, changes under
  `services/` stashed), with the process clock at 02:00 Athens: the two tests fail.
- `red.txt`: the new tests with `get_now` overridden but the handlers still reading
  `datetime.now(UTC)`: 6 fail, because the override has no effect (the seeds sit on
  17/12 while the handlers see 23/12, so everything looks stale).
- `green.txt`: after the handlers take `now: Now`: 17 passed.
- `clock-mutation.txt`: `get_now()` changed to a naive `datetime.now()`: `test_clock`
  fails. Restored afterwards.
- `night-after.txt`: the whole integration suite with the process clock at 02:00, 06:59
  and 23:01 Athens: 78 passed each time.
- `test-int.txt`: `make test-int` on the real clock (12:02 EET): 78 passed.
- `test.txt`: `make test`: 143 Python unit tests and 196 web tests passed.
- `lint.txt`: `make lint`: types check, ruff, ruff format, mypy, `tsc`, all clean.
- `live.txt`: the running stack after uvicorn reloaded the change: the three handlers
  answer 200; the generated API files have no diff.
- `night_clock.py`: the pytest plugin behind the night runs. It moves the process clock
  with time-machine, which is not a project dependency:

  ```sh
  ILEKTRON_FAKE_NOW=2026-12-24T02:00:00+02:00 PYTHONPATH=docs/evidence/f3-t3 \
    uv run --with time-machine pytest -p night_clock -m integration
  ```
