# Φ3-T4 evidence: rate limits in Redis and a one-minute cache on /stations/summary

The decision and its limits are in [ADR 0015](../../adr/0015-rate-limits-and-summary-cache.md).

## What changed

- `services/api/ilektron_api/ratelimit.py` adds the `RateLimit` router dependency. It
  uses a fixed window per policy and client, and refuses with 429 problem+json and
  `Retry-After`. There are two policies, `read` (300 a minute, every public GET) and
  `compute` (120 a minute, `POST /v1/cost/estimate`). The client is its IPv4 address
  or IPv6 /64, stored only as an HMAC. While Redis is down or slow, the limiter fails
  open.
- `services/api/ilektron_api/cache.py` adds `ResponseCache`, whose entries carry
  their `computed_at`. Freshness is judged on the `Now` clock, so tests pin it through
  `get_now`. `/stations/summary` uses it for 60 s and sends `Age` on a hit.
- `main.py` attaches the policies where it includes each router (health has none).
  The Redis client now gives up after 0.25 s to connect and 0.25 s per reply, instead
  of 5 s each.
- `ProblemError` carries response headers. `Settings` gains `ratelimit_key`, a secret
  kept out of the logs.
- `infra/compose.yaml`: uvicorn now trusts `X-Forwarded-For` from both of Docker's
  bridge pools (see `client-address.txt`).
- The tests use Redis db 15 (`redis_db` in `conftest.py`). db 0 is the dev API's.

No response model changed, so `openapi.json` and `schema.d.ts` are as they were
(`api-types-check` passes in `lint.txt`).

## Files

| File | What it shows |
|---|---|
| `red.txt` | The new tests before any production code. The two rate-limit modules fail to import because `ratelimit.py` does not exist yet. Four summary-cache tests and the logging test fail. |
| `red-failopen.txt` | The fail-open tests against the first limiter, which had no `RedisError` handling and redis-py's 5 s timeouts. Three fail: a refused connection raises `ConnectionError`, and a Redis that never replies or never accepts raises `TimeoutError` after 5 s. |
| `red-cache-redis-down.txt` | The cache without `RedisError` handling. With Redis down, `/stations/summary` raises instead of computing the response. |
| `mutation-coverage.txt` | `test_every_public_operation_is_limited` against a `main.py` that leaves the networks router without a limit. It fails on `GET /v1/networks`, which answers 200 and counts against no policy. |
| `green.txt` | The 27 tests this task added, all passing. |
| `test.txt` | `make test`: 159 Python unit tests and 196 web tests pass. |
| `test-int.txt` | `make test-int`: 89 integration tests pass. |
| `lint.txt` | `make lint`: API types up to date, ruff, ruff format, mypy and tsc, exit 0. |
| `live.txt` | The running stack through Caddy, in five sections, listed below. |
| `client-address.txt` | A bug found in the live check, and its fix. Behind Caddy every visitor counted as one client, the compose network's gateway, because uvicorn trusted `X-Forwarded-For` only from 172.16.0.0/12 and `ilektron_default` is 192.168.16.0/20. The file has before and after runs with two clients (127.0.0.1 and 127.0.0.2). |
| `malformed-json.txt` | A limit the limiter cannot apply. A POST whose body does not parse as JSON gets 422 before `RateLimit` runs, so it is never counted: 130 such requests against a limit of 120 were all answered. |

The five sections of `live.txt`:
1. The summary, computed fresh, with its cache entry.
2. The same entry served 13 s later with `Age: 13`.
3. A burst that is refused at request 301 with `Retry-After: 44`.
4. The counters in Redis, none of which holds an address.
5. The reload that gave 127.0.0.1 a new client id partway through: without
   `ILEKTRON_RATELIMIT_KEY`, each process draws its own HMAC key.

The scripts behind `live.txt`, `client-address.txt` and `malformed-json.txt`
(`burst.py`, `two_clients.py`, `malformed.py`) were throwaway httpx loops. Each file
describes what its script did next to the command.
