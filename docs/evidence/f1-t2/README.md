# Φ1-T2 evidence: schema, migration 0002 and the staged swap

Captured 2026-12-17 on the dev stack (Postgres 16 + PostGIS on :5442), with the MYFAH
files fetched at 11:24 UTC (the same files as `../f1-t1/`). Data: ΜΥΦΑΗ, CC BY 4.0.

## What was built

- `packages/py-db` (`ilektron_db`): models, session helpers and the Alembic migrations,
  shared by the API and the worker (ADR 0011).
- Migration `0002`: `operators`, `brands`, `locations` (geography Point 4326, `publish`,
  `is_test`, `removed_at`), `evses` (bigint id, `UNIQUE(location_id, ocpi_uid)`, `status`,
  `status_since`, `removed_at`), `connectors`, `tariffs` (`UNIQUE content_hash`, `elements`
  and `raw` jsonb), `tariff_price_components` (NUMERIC price and VAT), `connector_tariffs`,
  `sync_runs`, `status_events` (`PARTITION BY RANGE (observed_at)`, this month and the
  next), `operator_heartbeats` and `data_quality_issues` (empty until Φ1-T6).
  `owner_name` is stored and never exposed (Φ1-T5 keeps it out of the API).
- `config/exclusions.yaml`: test locations (`GR-JLT-S485`) stored with `is_test = true`.
- `services/worker/ilektron_worker/collector/swap.py`: one transaction per file. The file
  is copied into temp staging tables, checked (more than 10 % fewer valid locations than
  active ones: `rejected`), then applied with set-based statements. Static: upsert, and
  `removed_at` for what is gone (back to NULL when it returns); a location that failed
  validation is held as it was. Dynamic: status and tariffs for known, not removed
  `(location_id, uid)` only; unknown ones are counted, never created. Any error rolls the
  whole file back and leaves a `failed` row in `sync_runs`.
- `python -m ilektron_worker.collector <files>`: loads local files (`collector-load.jsonl`).

Out of scope here, as agreed: status events on transitions, the stale rule and
conditional GET (Φ1-T3/T4). `status_events` is empty.

## Proof

- `alembic.log`: on a scratch database, `downgrade 0001` leaves only `alembic_version`
  and `spatial_ref_sys`, `upgrade head` brings back every table and both partitions, and
  `alembic check` reports no difference between the models and the migration.
- `pytest.txt`: 16 integration tests (`pytest -m integration`) on a throwaway
  `ilektron_test` database, all passing; 62 unit tests passing; ruff and mypy clean.
  The swap tests cover idempotency (table snapshots equal after a second run), `removed_at`
  set and cleared for a location and a single EVSE, a held invalid location, rollback of a
  swap that fails half way (connector step), a rejected large drop, unknown dynamic pairs,
  a status transition, a price change, and the full files against the parser summary.
- `collector-load.jsonl` and `sql-counts.txt`: the full files loaded twice into the dev
  database (static, dynamic, static, dynamic).

| | first pass | second pass |
|---|---|---|
| Static: new locations / EVSEs / connectors | 4,398 / 10,279 / 10,558 | 0 / 0 / 0 |
| Dynamic: status changes / tariff links added | 1,169 / 9,195 | 0 / 0 |
| Dynamic: unknown locations / EVSEs / connectors | 2 / 41 / 41 | 2 / 41 / 41 |
| Time per file (parse + swap) | 1.47 s / 1.32 s | 1.38 s / 1.21 s |

Database after the load: 4,398 locations (4,359 `publish=true`, 0 test, 0 removed),
46 operators, 10,279 EVSEs, 10,558 connectors (55 without a power value), 115 distinct
tariffs with 194 price components, 9,195 connector-tariff links. The counts match the
parser summary of `../f1-t1/full-feed-summary.jsonl`. The 1,169 status changes on the first
dynamic pass are EVSEs whose status in the static file differed from the dynamic one.
`GR-JLT-S485` is not in today's files, so no location is flagged as a test.
