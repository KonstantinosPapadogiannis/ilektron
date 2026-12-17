# Φ1-T4 evidence: `status_events`, the N1 stale rule, `operator_heartbeats`, partitions

Captured 2026-12-17 against `ilektron_test` on the dev stack (Postgres 16 + PostGIS on
:5442). Data: ΜΥΦΑΗ, CC BY 4.0. The four pieces left out of Φ1-T3 (commit `5d67d19`):
`status_events`, the stale rule, `operator_heartbeats`, partition maintenance.

## What was built

- `collector/swap.py`: `_apply_dynamic` now writes one `status_events` row per EVSE
  status transition (never on first appearance — the static seed sets the initial
  status, which is not a transition) and upserts every seen operator's
  `operator_heartbeats` row: `checked_at` moves on every pass, `last_change_at` only on
  a real transition, taken from the source's `last_updated` of that change. Both writes
  happen in the same transaction as the rest of the swap.
  - Along the way, fixed a latent bug the new write exposed: `status_events.sync_run_id`
    is a `NOT DEFERRABLE` FK to `sync_runs.id`, so the referencing insert cannot happen
    before the `sync_runs` row exists — even inside the same transaction, the check
    fires at the end of the `INSERT` statement, not at commit. `_record_run` used to
    `INSERT ... RETURNING id` only after `apply()` returned. Replaced with
    `_reserve_run`, which inserts a real placeholder row (throwaway `outcome`/
    `duration_ms`) before `apply()` runs, and changed `_record_run` to `UPDATE` that row
    with the final values at the end — the FK target exists from the start.
- `collector/staleness.py` (new): `is_stale(last_change_at, now)`, a pure function for
  the N1 stale rule — an operator's EVSEs read "no recent update" once no EVSE of that
  operator has changed for over two hours, but only while checked inside 07:00-23:00
  Europe/Athens (a quiet night is normal and never flagged). The gap is measured on real
  elapsed time, so a silence that began before the window still counts once `now` is
  inside it.
- `collector/retention.py` (new): `ensure_partitions(engine, now)` — the migration seeds
  the month it runs in and the next one; this keeps the next month always created ahead
  of need and drops whole months once their range is older than the 13-month retention
  (plan, decision 12). A dropped month's rows are gone with it: past 13 months they keep
  no value for M6's same-month-last-year comparison, so dropping the partition outright
  is correct, not just convenient.
- `main.py`: a third scheduled job, `retention`, runs `ensure_partitions` every 24h
  alongside the existing `sync-dynamic`/`sync-static` jobs (same `max_instances=1,
  coalesce=True`).

Not wired up here, by design: there is no station-status API endpoint yet to consume
`is_stale()` (the `ilektron_api` service only has `health.py` so far) — that consumption
is M2/API's job in a later phase. This task's deliverable is the tested pure rule plus
the `operator_heartbeats` data it reads.

## Proof

- `ruff.txt` and `uv run ruff format --check .` (83 files already formatted): clean
  across the whole repo. `mypy.txt`: clean across 25 source files.
- `pytest-unit.txt`: 81 unit tests for the worker service, all passing — 9 new
  `test_staleness.py` cases (fresh change, over/exactly 2h, no change ever during vs.
  outside the window, a gap starting before the window still counting once inside it,
  both window boundaries, naive datetimes rejected) plus the existing 72.
- `pytest-integration.txt`: 28 integration tests for the worker service, all passing —
  4 new cases in `test_swap_integration.py` (a transition writes one `status_events` row
  with the right `previous_status`/`source_last_updated`/`sync_run_id`, is idempotent on
  a repeated identical pass, and a second real transition adds a second row without
  touching the first; an EVSE's first appearance via the static seed writes no event;
  `operator_heartbeats.checked_at` moves on every pass while `last_change_at` only moves
  on a real transition; every operator seen in a dynamic pass gets exactly one heartbeat
  row, not duplicated on repeat) plus 4 new cases in `test_retention.py` (a same-month
  pass creates and drops nothing; running near the end of a month creates the month
  after next, idempotently; a partition past the 13-month cutoff is dropped; one still
  inside the window is kept) plus the existing 20.
  - The shared `dynamic.json` fixture already differs from `static.json` on 26 EVSEs
    (used elsewhere to test ordinary status updates) — the new status-event/heartbeat
    tests that need a genuine "nothing changed yet" baseline use a new `_frozen_dynamic()`
    test helper that forces every known EVSE's status back to the static seed's, rather
    than assuming the full fixture is a no-op.
- `demo.txt`: one script run against `ilektron_test`, showing (loading the fixtures,
  then flipping one EVSE to `CHARGING`): the swap counts (`status_changes: 25` — the 26
  fixture diffs minus the one dynamic-only EVSE with no static counterpart), the written
  `status_events` row for that EVSE, the "DEI Blue" operator's heartbeat row moving to
  that change's `last_updated`, `is_stale()` returning `True` two hours later inside the
  day window, the real `status_events` partitions on the table (`pg_inherits`), and a
  same-month `ensure_partitions` call doing nothing.

## Follow-ups

- Thresholds for the stale rule (the 2h gap, the 07:00-23:00 window) are to be
  revisited after 24h of live collection, per decision N1 itself.
- `is_stale()` has no caller yet; wire it in once there is a station-status endpoint.
