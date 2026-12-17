# Φ1-T3 evidence: conditional GET, scheduler and `make sync-once`

Captured 2026-12-17 on the dev stack (Postgres 16 + PostGIS on :5442, worker rebuilt
with this change). Data: ΜΥΦΑΗ, CC BY 4.0.

## What was built

- `services/worker/ilektron_worker/collector/fetch.py`: one conditional GET of a MYFAH
  file. Sends `If-None-Match`/`If-Modified-Since` from the feed's last **ok** `sync_runs`
  row (`last_validators`); a `304` returns `not_modified` with no body, a `200` returns
  the bytes and the fresh `etag`/`last-modified`/`cache-control: max-age`. Anything else
  — timeout, connection error, a status that is not `200`/`304`, or a body over the
  64 MB cap (checked both via `content-length` and while streaming, so a body with no
  `content-length` still cannot be buffered without bound) — raises `FetchError`. No
  `Accept` header is sent: the registry's IIS server answers `406` to one it does not
  like (hit live during this task, see `sync-runs.txt` rows 5–6 below; fixed by dropping
  the header, since `parse.py` already accepts either a zip or a bare JSON body).
- `collector/swap.py`: added `record_not_modified_run` (symmetric with the existing
  `record_failed_run`) and widened `Outcome` to include `"not_modified"`.
- `collector/sync.py`: `sync_feed` wires fetch → parse → swap for one feed and never
  raises — a fetch failure, parse failure (`FeedError`, e.g. a cut zip) or swap failure
  all come back as a `SwapResult` with `outcome="failed"`, same shape as `ok`/`rejected`/
  `not_modified`. Updates the three metrics (`ilektron_sync_last_success_timestamp`,
  `ilektron_sync_duration_seconds`, `ilektron_sync_errors_total`, all labelled `feed`)
  before returning.
- `collector/sync_once.py` + `make sync-once`: one pass of static then dynamic, prints a
  JSON line per feed, exits non-zero if either ends up `rejected`/`failed`.
- `ilektron_worker/main.py`: on startup, both feeds are fetched once (so there is live
  data immediately rather than after the first interval), then the scheduler starts two
  jobs — `sync-dynamic` every 300 s (N2), `sync-static` every hour (ADR 0006), both
  `max_instances=1, coalesce=True` so a slow run is skipped rather than overlapped (on
  top of the swap's own advisory lock).

Out of scope here, as agreed: `status_events`, partitions and the stale rule (Φ1-T4).

## Proof

- `ruff.txt`, `uv run ruff format --check .` (78 files already formatted) and `mypy.txt`:
  clean across the whole repo.
- `pytest-unit.txt`: 80 unit tests, all passing — `test_fetch.py` (18 new: 200/304 header
  round trip, the etag fallback when a 304 omits it, every non-2xx/304 status as a
  parametrized case, timeout, connection error, content-length over the cap, and a
  streamed body over the cap with no content-length at all) plus the existing 62.
- `pytest-integration.txt`: 23 integration tests against `ilektron_test`, all passing —
  `test_sync_integration.py` (7 new, HTTP mocked with `httpx.MockTransport` so the
  conditional-GET round trip is real while the network is not): a `200` swaps and
  records `ok`; a second pass sends the stored `etag`/`last-modified` and a `304` leaves
  `locations` untouched; a `304` after an in-between `failed` run still conditions on
  the last **ok** etag, not the failed run's; a cut zip (`FeedError`) is recorded
  `failed` with the prior good data untouched; a `5xx` and a timeout are both recorded
  `failed` without writing to any data table; `last_validators` reads back what a prior
  `ok` run wrote — plus the existing 16.
- `sync-once-pass1.jsonl` / `sync-once-pass2.jsonl`: two back-to-back `make sync-once`
  runs against the live registry. Both feeds come back `not_modified` in both passes
  (the stack's last `ok` fetch, run 7/8 below, was itself only minutes old) — exit code
  0 both times.
- `sync-runs.txt`: `sync_runs` right before and across the two passes above. Run 7/8 is
  the one real `200` fetch of this task (triggered by the worker's own startup fetch,
  not by `sync-once`); runs 9–12 are the two `sync-once` passes, all `http_status=304`,
  same `etag` as 7/8, `outcome=not_modified`. Rows 5–6 are the live `406` this task found
  and fixed (see above) — kept in the table as the evidence of that bug, not scrubbed.
- Table counts straight after runs 9–12 (`locations` 4,398, `evses` 10,279, `connectors`
  10,558) match the Φ1-T2 evidence exactly, confirming the two `not_modified` passes
  wrote no `sync_runs` row's worth of anything else.
- `metrics.txt`: `/metrics` on the worker (port 8713) after the startup fetch, showing
  `ilektron_sync_last_success_timestamp` set for both feeds and one observation each in
  `ilektron_sync_duration_seconds`.
- Worker container logs (not saved verbatim, summarized here): on rebuild, the scheduler
  registers `heartbeat`, `sync-dynamic`, `sync-static`, fetches both feeds once before
  `"Scheduler started"`, then logs one `"sync run"` line per attempt with `feed`,
  `outcome` and `run_id` — no stack trace, no overlap warning.
