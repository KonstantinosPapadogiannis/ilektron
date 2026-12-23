# 0019. One SQL statement per request, held by a test

Status: Proposed. Implemented in Φ3-T8.

## Context
ADR 0017 made `GET /api/v1/status` and the network detail answer in one statement and
said Φ3-T8 would assert this for every endpoint. Each statement is a round trip to
Postgres and a separate snapshot under READ COMMITTED: two statements in one request can
see the sync worker's write between them. Counted before this task, 14 of the 18
operations already ran what they should; four did not. The summary ran 4 statements
(EVSEs by status, stations by brand, sockets, most powerful), the station list 2 (the
page's ids, then their rows), and tariffs and history 2 each (does the station exist,
then the rows).

## Decision
**The test.** `services/api/tests/test_query_count_integration.py` takes every operation
from `app.openapi()["paths"]`. FastAPI 0.168 keeps included routers unflattened in
`app.routes`, so walking the routes would miss them. Each operation has its probes
declared in `_probes`: a request, the status it gets and how many statements it may run.
The operations found must be exactly the ones declared, so a new route fails the test
until someone writes down what it costs. The count comes from `before_cursor_execute`
on `app.state.engine.sync_engine`, the engine the lifespan creates, and the test checks
that the sessionmaker is bound to it. BEGIN, COMMIT and ROLLBACK go through asyncpg's
transaction API and the pool's pre-ping through the dialect, so none of them is counted.

**What each operation may run.**

| Operation | Statements |
|---|---|
| `GET /healthz`, `GET /v1/sources`, `GET /v1/enquiries/token` | 0: no database |
| `GET /v1/stations/summary` | 1 when computed, 0 from the 60 s cache (ADR 0015) |
| `GET /v1/stations` with a cursor that does not decode | 0: 400 before the query |
| `GET /v1/stations/{id}`, `/tariffs`, `/history`, `GET /v1/networks/{slug}` | 1, also for a 404 |
| every other operation, incl. `GET /readyz` and `POST /v1/enquiries` | 1 |

A request that fails validation (422) never reaches the handler and runs none.

**The four merges.**
- *Summary.* One statement of CTEs (visible locations with their brand, live EVSEs with
  the operator's last change, connectors, max DC power per location, the top five by it)
  returns one row: EVSEs grouped by (raw status, last change), stations per brand,
  sockets per standard, the top five as ordered `array_agg`s and the two DC counts. The
  N1 rule (`effective_status`) needs the clock, so Python applies it per group, as it
  did per row before.
- *Station list.* `ids` takes one location more than the page holds, `page` the first
  `limit` of them, and the outer select returns the page's EVSE and connector rows with
  `(SELECT count(*) FROM ids) > :limit AS has_more` on each. The next cursor is the last
  row's `(last_updated, id)`, which is the page's last station, because rows come in
  page order. The sort in Python by the id list is gone.
- *Tariffs and history.* The query starts from the visible station and LEFT JOINs the
  rows: a parenthesised join tree for tariffs, `LEFT JOIN LATERAL ... LIMIT` for history.
  No row at all means the station is not visible: 404. One row whose joined columns are
  all NULL means it is visible and has nothing: 200 with an empty list. The separate
  existence check is gone.

## Consequences
- `sockets` and `stations_by_brand` in the summary now come back in a fixed order:
  largest first, then by label, as in the network detail. Before, it was whatever order
  the aggregate produced. The web app does not depend on it (it looks sockets up by
  name and reads only `total_stations`).
- The merged answers were compared with the old ones on the dev database, both routers
  in one REPEATABLE READ transaction (`docs/evidence/f3-t8/equivalence.txt`): the
  summary, every page of the list at limit 100 and 7 with and without
  `status=available`, the tariffs of all 4,414 locations plus three unknown ids, and up
  to three history pages for 274 stations. All equal.
- Time per call, median of 15 on the same snapshot: the summary 88 → 29 ms, tariffs and
  history about 0.9 → 0.5 ms. The list did not get faster (16.0 → 16.7 ms at 25,
  17.7 → 20.6 ms at 100; the first run gave 12.0 → 12.4 and 16.7 → 16.1): the API and
  Postgres share a host, so a round trip costs little, and the work is in the joins.
  It is one snapshot now, which was the point.
- An endpoint that needs a second statement has to say so in `_probes` and in review,
  rather than slip in. `SET` for a session setting counts too, which is why search does
  not set its trigram threshold (ADR 0018).
- The test measures the probes it is given, not every path through a handler. A branch
  that no probe takes can add a statement unseen.
