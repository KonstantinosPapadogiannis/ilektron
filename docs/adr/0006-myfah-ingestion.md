# 0006. ΜΥΦΑΗ ingestion

Status: Proposed. Implemented in Φ1.

## Context
The national registry publishes a static and a dynamic OCPI 2.2 JSON file
(UTF-8 with BOM, UTC timestamps without zone, `max-age=300`, ETag and
Last-Modified, 304 supported). Tariffs live in the dynamic file. 330 EVSE `uid`
values repeat across locations. Data is CC BY 4.0 and must be attributed.

## Decision
- Dynamic file every 5 minutes, static file at start and hourly, both with
  conditional GET; a 304 writes nothing but a `sync_runs` row.
- Validate shape and counts; reject a file whose location count drops by more
  than 10 %. Load into staging and swap in one transaction; removed rows get
  `removed_at`.
- Tariffs have no `id` or `last_updated` in the registry; a tariff is identified by the
  SHA-256 of its normalised content (`content_hash`), so `"6"` and `"6.0"` VAT match.
- EVSE identity is `(location_id, uid)`; `status_events` keys on the internal
  `evses.id` and gets a row only on a status transition.
- Stale rule per operator (decision N1).

## Consequences
- The last good snapshot keeps serving when the source is down; the UI shows its age.
- Every number in the UI comes from the database, never from copy.
