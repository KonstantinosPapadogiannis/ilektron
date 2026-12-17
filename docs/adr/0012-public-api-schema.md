# 0012. Public API schema: pagination, staleness masking, errors

Status: Accepted. Implemented in Φ1-T5 (stations/EVSEs) and Φ3-T1 (summary, networks,
search, meta, tariffs, history).

## Context
`GET /api/v1/stations` and `GET /api/v1/stations/{id}` are the first public endpoints
and set the shape every later router copies. Three things needed a decision before
writing them: how pages are requested, how a stale operator's EVSEs are shown (N1,
`is_stale()` from Φ1-T4 had no consumer yet), and what "available now" (M2) means
against that staleness rule.

## Decision

**Pagination.** Keyset, not offset: `limit` (default 25, max 100) and an opaque
`cursor`. The cursor is base64url of `"{last_updated.isoformat()}\u0000{id}"`, the same
pair the query orders and filters on (`locations.last_updated` descending can repeat
across rows; `id` breaks ties and makes the cursor exact). The response carries
`next_cursor` (null on the last page) instead of a page count, since `COUNT(*)` over
~4,400 geo rows on every request buys nothing an operator-grade API needs yet.

**Staleness masking (N1 consumer).** A location's EVSEs never show their raw OCPI
`status` as-is. Each EVSE's `effective_status` is computed at request time from
`is_stale(operator_heartbeats.last_change_at, now())` for its operator:
- stale → `effective_status = "UNKNOWN"`, `stale = true` (an OCPI-legal status, not a
  new one — existing clients that only know OCPI statuses still work).
- not stale → `effective_status` = the real status, `stale = false`.

The raw `status` field stays in the response for debugging/admin, but every filter and
every "is this usable" decision in the API and the frontend reads `effective_status`,
never `status`. This is the one and only place `is_stale()` is called on the read path.

**"Available now" (M2 prerequisite).** `GET /api/v1/stations?status=available` keeps
only locations with at least one EVSE whose `effective_status == AVAILABLE`. A stale
operator can therefore never appear under this filter, even if its last known status
was AVAILABLE — this is the rule's whole point (plan §"Κατάσταση").

**Errors.** Every error is problem+json (already in `ilektron_common.problem`,
Φ0). `GET /api/v1/stations/{id}` on an unknown or soft-deleted (`removed_at` set) id
is `404 not_found`; it never 500s on a missing id and never falls back to a guess.

## Consequences
- Every later list endpoint (networks, vehicles, admin) reuses the same cursor shape
  instead of inventing its own.
- `effective_status`/`stale` must be documented in the OpenAPI description, since it is
  the field every consumer (frontend, MCP tools in Φ9) is required to read instead of
  `status`.
- The brand/display name on a location stays `null` until brand resolution lands
  (`brands.yaml`, not yet implemented) — the API exposes `brand: null` rather than
  inventing a name from `operator`/`owner_name`, matching the project rule against
  fabricated data.
- `/stations/geo` (Φ1-T6) and `/stations/summary`, `/stations/{id}/tariffs`,
  `/stations/{id}/history`, `/networks`, `/search` (Φ3-T1) all follow these same
  conventions: problem+json errors, the same keyset cursor shape (history's own cursor
  orders on `(observed_at, evse_id)` instead of `(last_updated, id)`), and
  `effective_status`/`stale` wherever live status is involved.
