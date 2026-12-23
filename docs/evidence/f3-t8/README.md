# Φ3-T8: one SQL statement per request (ADR 0019)

- `red.txt`: the new `test_query_count_integration.py` before the merges. 14 of the 18
  operations already run what they declare; four do not: the summary runs 4 statements,
  the station list 2, tariffs and history 2 each (their 404 already ran 1).
- `test-int.txt`: integration tests, incl. the query-count test. Every operation in the
  OpenAPI document has to be declared in `_probes`, and the probes cover the list with a
  status filter, a next page and a bad cursor (400, 0 statements); the summary computed
  (1) and then from the cache (0); tariffs and history for a station with rows, one
  without (200 with an empty list) and an unknown one (404); `/v1/status` with a known
  and an unknown id; a 204 enquiry with a real form token. The data is seeded on the
  real schema; the clock is the real time because `status_events` is partitioned
  around today.
- `test.txt`: unit tests (Python and web), unchanged by this task.
- `equivalence.txt` (from `equivalence.py`): the router at HEAD against the working tree
  on the dev database, both in one REPEATABLE READ, READ ONLY transaction so they see the
  same snapshot while the worker syncs. The summary, all 44 and 621 pages of the list
  (limit 100 and 7, with and without `status=available`), the tariffs of 4,414 ids
  (3,317 with tariffs, 1,027 without, 70 hidden or unknown: 404) and 879 history pages
  of 274 stations answer the same. Then the statement count and the median time per
  call on that snapshot: the summary 4 → 1 statement, 88 → 29 ms.
- `lint.txt`: ruff, mypy, web typecheck, API types up to date (no route or schema
  changed), and `mypy --strict` on the changed modules and the equivalence script.
- `live.txt` (from `live.sh`): the dev API through Caddy (:8740). The summary computed
  (72 ms) and from the cache (4.5 ms); a list page with a next cursor; 29 tariffs and
  five history events for GR-HEC-SE001; 404 problem+json for an unknown station on
  tariffs and history.
