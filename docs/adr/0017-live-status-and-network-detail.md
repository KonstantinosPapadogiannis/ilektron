# 0017. Live status for many stations, and the network detail

Status: Accepted. Implemented in Φ3-T6. Amended 25/12/2026: N1 holds through the night,
so the ETag no longer changes at 23:00 (ADR 0031).

## Context
The plan lists `GET /api/v1/status?ids=` and `GET /api/v1/networks/{slug}` (§2.4). The
first serves the frontend's polling: every 60 s, with `If-None-Match`, so that an
unchanged answer costs a 304 (§2.1). It replaces the mockup's per-station calls (§2.8).
The second feeds the network page, which must say plainly when a provider publishes no
prices in ΜΥΦΑΗ (§1.1: BLINK 0/628 connectors, Electrip 0/232).

## Decision
**`ids` is a repeated parameter** (`?ids=A&ids=B`), never a comma-joined list. OCPI
location ids are CiString and the feed already has one with a space
(`GR-HEC-SR010 t`); a comma is just as legal. 1 to 100 ids (`Query(min_length=1,
max_length=100)`, so OpenAPI shows `minItems`/`maxItems`); outside that, 422
`validation_failed`. 100 ids of the feed's longest (44 characters) fit in a 6 KB
request line. A repeated id is answered once.

**The answer** is `{items, missing}`. `items` keeps the asked order and holds, per
station, its live EVSEs with `id`, `effective_status`, `stale` and `last_updated`. The
raw OCPI status is not sent: consumers read `effective_status` (ADR 0012), and a field
nobody should read would only grow the body polled every minute. `missing` lists every
asked id with nothing to show: unknown, removed, not published, test, or without a live
EVSE. The frontend then drops it from its view instead of retrying it.

**The ETag is taken over the body**, the SHA-256 of the serialized response, not over
the rows. The N1 rule masks a quiet operator without any row changing: at 07:00 Athens,
and by day once it passes two quiet hours (ADRs 0012 and 0031); an ETag over `last_updated` would hand out a 304
for a body that is no longer true. The cost is one serialization per request, which the
200 needs anyway.

**`Cache-Control: no-cache`**: a cache may keep the answer but asks again before every
reuse, so the status is never older than the last poll. The 304 is a bare response with
the same `ETag` and `Cache-Control` and no body.

**`If-None-Match`** uses the weak comparison of RFC 9110 §13.1.2: `W/` is ignored, the
header may list several tags, `*` matches. The helper (`etag.py`) is shared with
`/stations/geo`, whose handler now uses it in place of its own code; its ETag (over the
ids and `last_updated` of the rows) and its 304 are unchanged.

**Behind Caddy.** `encode zstd gzip` appends `-zstd`/`-gzip` to a strong ETag it
compresses, and strips the suffix from an incoming `If-None-Match`, so the API only sees
the tags it issued (checked live, `docs/evidence/f3-t6/live.txt`). The 304 carries the
bare tag, without the suffix; the next `If-None-Match` with either form still matches.

**`/networks/{slug}`** returns, over the network's published, non-test, not removed
stations: `station_count` (the same locations as the `/networks` list, including those
without a live EVSE), `evse_count`, `evses_by_effective_status` (only the statuses that
occur), `dc_station_count`, `max_dc_kw`, `sockets` by count (largest first, with the
labels of `/stations`), `connector_count` and `connectors_with_tariff` (a connector with
two tariffs counts once). An unknown slug is 404 `not_found`, "Network not found".

**One query per endpoint.** The network detail is one statement: CTEs for the network,
its stations, EVSEs and connectors, and three aggregate subqueries joined to the network
row. EVSEs are grouped by (raw status, operator's `last_change_at`), and
`effective_status` is applied per group in Python: N1 depends only on those two values,
so a network of 3,630 EVSEs comes back as a handful of groups instead of 3,630 rows.
`/status` is one query too. Φ3-T8 will assert this for every endpoint.

## Consequences
- An operator's quiet spell turns all its EVSEs to `UNKNOWN` at once. The first poll after
  07:00, or after an operator passes two quiet hours by day, gets a new ETag and a 200
  even if nothing in the feed changed. 23:00 changes nothing (ADR 0031).
- A station whose EVSEs were all removed moves from `items` to `missing`; the frontend
  must treat that as "no live data", not as a client error.
- The 304's ETag differs from the 200's by Caddy's suffix. Browsers and `fetch` keep the
  cached body either way; a client that compares the two strings itself would see a
  change that is not one.
- Without a request-level cache, every poll runs the query. At 100 ids it reads at most
  100 locations and their EVSEs by primary key; if polling load grows, a short Redis
  cache keyed by the sorted ids is the next step (ADR 0015).
