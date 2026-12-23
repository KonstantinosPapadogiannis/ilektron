# Φ3-T6: GET /api/v1/status?ids= and GET /api/v1/networks/{slug} (ADR 0017)

- `red.txt`: the new tests before the code: `test_etag.py` stops at the missing
  `ilektron_api.etag`; 19 of the 20 new integration tests fail (404 for both routes) and
  so does the coverage test. The one that passed, the unknown-slug 404, matched
  Starlette's own 404 and fails once it checks the title. The geo handler's new
  empty-304 assertion passes on the old handler too, so moving the handler to `etag.py`
  is a refactor, not a fix.
- `test.txt`: unit tests (Python and web), incl. `test_etag.py` (weak comparison, lists,
  `*`).
- `test-int.txt`: integration tests, incl. `test_status_and_network_integration.py`
  (asked order, no raw status, N1 by day and by night, `missing`, ids with a space or a
  comma, 1..100 ids, ETag, 304, a new ETag when N1 changes the body without a row
  changing; the network counts, sockets, priced connectors, hidden stations, 404) and
  the coverage test with both routes under `read`.
- `lint.txt`: ruff, web typecheck, API types up to date, and `mypy --strict` on the new
  modules (the configured mypy files do not include `services/api`).
- `live.txt` (from `live.sh`): the dev stack through Caddy (:8740). A real station, the
  id with a space, a hidden and an unknown one, and a repeat; 304 with the compressed
  ETag; 422 without ids and at 101; DEI Blue and BLINK (0 of 628 connectors priced); 404.
