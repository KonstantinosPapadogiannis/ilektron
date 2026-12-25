# 0015. Rate limits and the summary cache in Redis

Status: Accepted. Implemented in Φ3-T4; the values approved on 23/12/2026. Amended
25/12/2026: N1 holds through the night, so nothing changes at 23:00 (ADR 0031).

## Context
The plan asks for rate limits in Redis on the public API (Φ3): per IP and per user,
stricter on auth and the assistant, and on the public computations and
`POST /enquiries` by name. A refusal is problem+json with `code` `rate_limited`. The
plan gives no numbers. It also asks for a 60″ cache on `GET /stations/summary`, the
home page's numbers: four queries over every station, with the same answer for every
visitor.

Two facts shape both. The summary counts `effective_status`, which depends on the
clock through N1: by day, 07:00 to 23:00, an operator with no change for more than
two hours shows as stale, and by night one with no change since before 21:00 stays
stale (ADR 0031). The API reads the clock only through `Now` (Φ3-T3), which
tests pin. And the API sits behind Caddy, which runs on the host network and reaches
it through the published port `127.0.0.1:8710`.

## Decision
**Policies.** There are two, each counted per client per minute (`ratelimit.py`).
`main.py` attaches them where it includes each router:

| Policy | Limit | Operations |
|---|---|---|
| `read` | 300 a minute | every public GET under `/v1`: stations (list, summary, geo, one, tariffs, history), networks, search, sync status, sources, meta |
| `compute` | 120 a minute | `POST /v1/cost/estimate` |

The numbers in this table, the 60 s summary cache and the 0.25 s Redis timeout below
were approved on 23/12/2026, at the close of Φ3, together with the enquiry limit of ADR
0016 (5 an hour). They are a judgement, not a measurement: a change comes from the 429s
in the access log, and is written here. The GETs that came after this task,
`/v1/status`, `/v1/networks/{slug}` and `/v1/enquiries/token`, count under `read` too.
`compute` is lower because each of its requests runs the tariff engine rather than
reading rows. It still allows two requests a second, because the planner estimates
again every time its inputs change. `/healthz` and `/readyz` have no limit, so the
compose healthcheck is never refused. Auth and the assistant will get their own,
stricter policies when they land; `POST /v1/enquiries` got its own in ADR 0016.

**Counting.** This is a fixed window. One `MULTI` runs
`INCR rl:{policy}:{client}:{window}` and `EXPIRE <key> 60 NX`, where `window` is the
epoch minute on the `Now` clock. The request that takes the count past the limit is
refused, and refused requests still count. Three alternatives were not chosen:
- a sliding log, which is exact but stores one sorted-set member per request;
- a sliding-window counter, which is smoother but needs two reads per request;
- GCRA in a Lua script, which is smooth and has an explicit burst.

A fixed window lets a client through twice the limit across a minute's boundary.
That is accepted, because these limits are against scrapers and runaway loops, not a
metered quota. A limit that must hold exactly needs one of the alternatives.

**Refusal.** The response is a `429` problem+json with `code: rate_limited` and a
`detail` that names the limit. `Retry-After` gives the whole seconds left in the
window, at least 1 (RFC 9110 §10.2.3). `ProblemError` takes `headers` for this. The
limiter is a router dependency, and FastAPI solves it before it validates the route's
parameters, so a client over the limit gets 429 before any validation or database
work. A body that does not parse as JSON is the one exception (see Consequences).

**Client.** The client is the address uvicorn reports, bucketed as follows:
- IPv4 counts as is.
- IPv6 counts by its /64, a subscriber's usual allocation, inside which privacy
  addresses rotate.
- An IPv4-mapped address counts as its IPv4.

The bucket goes into the key as HMAC-SHA256 truncated to 128 bits, so neither Redis
nor its RDB snapshots (`--save 60 1`) hold an address. A plain hash would not be
enough, because trying all 2³² IPv4 addresses undoes it. The HMAC key comes from
`ILEKTRON_RATELIMIT_KEY`, a secret kept out of the logs like the other keys. If it is
unset, each process draws 32 random bytes.

**Behind Caddy.** uvicorn takes the address from `X-Forwarded-For` only when the peer
is in `--forwarded-allow-ips`, and Caddy's requests arrive from the compose network's
gateway. compose therefore trusts `172.16.0.0/12,192.168.0.0/16`, the two pools Docker
draws bridge networks from. On the dev machine `ilektron_default` is 192.168.16.0/20.
The first cut trusted only 172.16.0.0/12, and the live check found that every visitor
counted as one client, the gateway (`docs/evidence/f3-t4/client-address.txt`). The
port is published on 127.0.0.1 only, so nothing outside the host can send a header
that uvicorn trusts.

**When Redis fails.** The limits fail open. On a `RedisError` the request is served
without a limit, and a warning is logged (`rate limit not applied`, with the policy
and the error's class, never the client or the key). The client waits at most 0.25 s
to connect and 0.25 s for each reply (`REDIS_TIMEOUT_S`, against redis-py's default of
5 s each), so a Redis that is down or hung holds a request back for under a second.
Losing the limits for a while is better than losing the public API along with its
counters.

**Summary cache.** `ResponseCache` (`cache.py`) stores the response together with the
time it was computed, `{"computed_at": …, "body": …}`, under `cache:stations:summary`
with `SET … EX 60`. Freshness is judged on the `Now` clock, not by Redis's TTL:
- An entry is served while `0 ≤ now − computed_at < 60 s`, so tests can pin it
  through `get_now`.
- An entry from a clock ahead of this one is recomputed.
- An entry that does not parse (for example, one from an older release) is a miss.
- So is a Redis that is down. The summary is then computed for that request.

A hit carries `Age` in whole seconds (RFC 9111 §5.1). The summary counts
`effective_status` as of `computed_at`, so the home page can trail N1 by up to a
minute: after 07:00, and when an operator passes two quiet hours by day. Nothing changes
at 23:00 (ADR 0031). The
station endpoints are not cached, because they show the status a driver acts on.

## Consequences
- Coverage is a test, not a convention. `test_every_public_operation_is_limited`
  walks the OpenAPI document and fails for any `/v1` operation that does not count
  against the policy `POLICY_OF` gives it, so a new route needs a policy before it
  merges (`mutation-coverage.txt`).
  - It walks the document because FastAPI 0.168 keeps included routers in
    `app.routes` as `_IncludedRouter`, not as their routes.
  - It cannot detect a route limited twice by the same policy: over the limit, the
    first limiter refuses before the second one runs.
- Without `ILEKTRON_RATELIMIT_KEY`, every restart starts every count again, including
  each `--reload` in dev (`live.txt` §4–5), and separate processes keep separate
  counts. Production has to set the key; processes that share it share one count
  (this is tested).
- A body that does not parse as JSON gets 422 before the limiter runs, so it is never
  counted (`malformed-json.txt`). It costs only a failed parse, so this stays.
- Clients behind one IPv4 address (CGNAT, an office) share one count. Per-user limits,
  which the plan also asks for, come with accounts.
- Redis evicts with `allkeys-lru` at 256 MB. Under memory pressure a counter can be
  evicted, and that client's count starts again.
- While Redis is down, every request logs a warning.
- `/readyz` has no limit and reaches the database and Redis. In production (Φ7) it
  should not be public, or it should get a policy. Φ7 also sets
  `--forwarded-allow-ips` to wherever its proxy connects from.
- The OpenAPI document does not declare 429, and it declares 422 as FastAPI's
  `HTTPValidationError` rather than problem+json. The generated client types therefore
  know neither shape.
- The summary does not have the following yet:
  - `Cache-Control` and `ETag`, which the plan also places in Φ3.
  - Protection against a stampede: when the entry expires, every request that arrives
    before the first recompute finishes computes it as well.
