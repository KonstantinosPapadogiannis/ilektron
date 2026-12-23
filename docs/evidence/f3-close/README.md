# Φ3 close: the plan's Φ3, point by point

What the plan asks of Φ3 («Φ3 · Δημόσιο API v1» in
[`docs/plan/2026-12-16-ilektron-plan.md`](../../plan/2026-12-16-ilektron-plan.md), with
the Φ3 rows of §1.3 and §10), set against what runs on 23/12/2026 at 298f2c5 plus this
commit, which changes only documents.

- `live.sh` → `live.txt`: the dev stack through Caddy (:8740), one section per point.
  Run from 17:00:02 to 17:01:06 EET, just after the clock hour turned, so §7 starts from an empty enquiry window
  (the limit is 5 per client per clock hour).
- `test.txt`: `make test`, 183 Python unit tests and 199 web tests, all passed.
- `test-int.txt`: `make test-int`, 170 integration tests against Postgres
  (`ilektron_test`) and Redis (db 15), all passed.
- `lint.txt`: `make lint` (the API types check, ruff, ruff format, mypy, web typecheck),
  then `make api-types`, after which `git status` shows no change to `openapi.json` or
  `schema.d.ts`.

## Point by point

| Plan | State | Evidence |
|---|---|---|
| The public endpoints of §2.4 | Done, with one gap. The 14 Φ3 endpoints are served. `GET /v1/stations` takes neither `bbox` nor `near`, and of the filters only `status=available`. `bbox` and `near` move to Φ4 (decided 23/12/2026), together with the radius query M2 needs anyway. | `live.txt` §1: 18 paths with one operation each, the 16 under `/api/v1` (the 14 of §2.4, `POST /v1/cost/estimate` of Φ2 and `GET /v1/enquiries/token` of ADR 0016) and the two health checks. §9: the list ignores both parameters, while the map feed takes a `bbox`. |
| problem+json with a stable `code` (also §1.3 row 7) | Done. An endpoint can return 13 codes today: `not_found`, `invalid_cursor`, `invalid_bbox`, `validation_failed`, `rate_limited`, `method_not_allowed`, `internal_error`, `tariff_not_found` and the five of the enquiry form. Tests assert all of them except `internal_error` and `method_not_allowed`; the latter shows live in §8. `errors.py` also maps the other HTTP statuses (`unauthenticated`, `forbidden`, `conflict` and others) for the routes to come. The web reads `code` (`client.ts`). The form shows `invalid_email` on its field and 429 as `contact.errRate`. On `form_token_invalid` it fetches a new token, and after `form_too_fast` it waits 3.5 s, the token's minimum age of 3 s plus a margin, and sends again. | `live.txt` §2, §5, §7, §8 |
| ETag and 304 | Done on the map feed and on `/v1/status`, through Caddy's compression too. Caddy adds `-gzip` or `-zstd` to the ETag of a compressed body and strips it from `If-None-Match`. Its 304 carries the backend's ETag, the one a browser keeps, and that ETag gets 304 again. | `live.txt` §3; `test_geo_etag_matches_on_an_unchanged_body`, `test_status_if_none_match_on_an_unchanged_body_is_304` |
| Cache-Control | Partial. `/v1/status` sends `no-cache` and the enquiry token `no-store`. The map feed has an ETag but no Cache-Control. The summary has neither (ADR 0015 lists this), and no other read sets Cache-Control. | `live.txt` §3, last lines |
| Cursor pagination | Done (ADR 0012). Three pages of five are disjoint; the cursor is `last_updated` and `id` of the page's last station; a cursor that does not decode is 400 `invalid_cursor`. | `live.txt` §4, §2 |
| Rate limits in Redis | Done (ADR 0015). The values were approved on 23/12/2026: 300 reads/min, 120 computations/min, 5 enquiries/hour, a 60 s summary cache, fail-open after 0.25 s. | `live.txt` §5: in one minute, 120 POSTs get 422 (an empty body fails validation, but each request counts) and the 121st gets 429 `rate_limited` with `Retry-After: 59`, as does a 122nd, while a GET in the same minute gets 200. `test_every_public_operation_is_limited` fails for any `/v1` operation without a policy. |
| CORS only for our own origin | Done by having one origin (ADR 0021): no middleware and no `Access-Control-*` header, so a page of another origin cannot read a response. | `live.txt` §8 |
| TypeScript client from the OpenAPI document | Done. `make api-types` writes `openapi.json` and generates `schema.d.ts`. `test_committed_openapi_matches_the_app` fails when the document drifts from the app, and `make lint` fails when the types are stale. The planner's types (`HandoverPoint`, `Vehicle`, `PlanRequest`, `HandoverPlan` in `types.ts`) stay hand-written until their endpoints land in Φ4. | `lint.txt`; `live.txt` §1: the served document equals the committed one apart from `servers` |
| Search with trigram, unaccent and a Greeklish table (also §10) | Done (ADR 0018), plus the English names of Greek places (ADR 0020). | `live.txt` §6: Μυτιλήνη, μυτιληνη, ΜΥΤΙΛΗΝΗ, Mytilini, MYTILINI and Mytilene give the same 17 stations in the same order. |
| Contact with honeypot, time token and consent (also §1.3 row 9, for its Φ3 part) | Done (ADR 0016). | `live.txt` §7: the token comes with `no-store`. With consent unticked the POST is 422 `consent_required`, straight after the token 422 `form_too_fast` with `Retry-After: 3`, with the honeypot filled 204, and with the same token again 422 `form_token_invalid`. `contact_messages` has 0 rows before and after. |
| Proof: `If-None-Match` gives 304, in httpx tests | Done | the two tests in the ETag row |
| Proof: one SQL query per endpoint, counted by an SQLAlchemy event (also §1.3 row 6) | Done (ADR 0019): every operation of the OpenAPI document runs what `_probes` declares, at most one statement, counted by `before_cursor_execute`. The summary's Redis cache (ADR 0015) and the ETags cover the rest of row 6. | `test_each_operation_runs_its_declared_statements` in `test-int.txt` |
| Risk: the map's GeoJSON is ~1 MB; a compact format, brotli and an ETag | The compact format and the ETag are done. Brotli is not: stock Caddy compresses with zstd and gzip only. | `live.txt` §3: the feed is 776,658 bytes uncompressed, 129,123 with gzip and 131,464 with zstd. |
| `/api` without a version (§1.3 row 14) | Done: all routes are under `/api/v1` except `/api/healthz` and `/api/readyz`, and `/api/meta` is 404. | `live.txt` §1 |
| Files: `routers/*.py`, `problem.py`, `etag.py`, `ratelimit.py`, `schema.d.ts` | The same parts, laid out by domain. There is one `router.py` per domain in `services/api/ilektron_api/` (stations, status, cost, networks, search, meta, enquiries). The problem type is in `packages/py-common/ilektron_common/problem.py`, and the API's error handlers are in `errors.py`. `etag.py`, `ratelimit.py` and `apps/web/src/lib/api/schema.d.ts` are as planned. | |

## What this commit changes
- [ADR 0021](../../adr/0021-same-origin-no-cors.md): one origin, no CORS middleware.
- ADR 0015 records the approval of the values; ADR 0016 the approval of its limit.
- ADRs 0006, 0008 and 0013 to 0020 become `Accepted`, since their phases have landed.
  0007, 0009 and 0010 stay `Proposed` until Φ10, Φ11 and Φ9.
- README: the status line, the API table, the test counts, the design decisions and the
  roadmap. The README described the station list as taking a point or a box, which it
  never did; it now says what the list takes, and that the rest comes in Φ4.

## Open, carried forward
- `near` and `bbox` on `GET /v1/stations`: Φ4.
- Cache-Control on the map feed, the summary and the other reads; an ETag and stampede
  protection for the summary (ADR 0015).
- 429 and the actual 422 body are not in the OpenAPI document (ADR 0015).
- A 405 has no `Allow` header, because `_http` in `errors.py` drops the headers of an
  HTTPException.
- `instance` is not consistent: the 404 of a station or of a network gives the path without `/api`
  (`/v1/stations/GR-NOPE-0`), and every other problem in `live.txt` gives it with `/api`
  (`/api/v1/stations`, `/api/v1/no-such-route`).
- `internal_error` and `method_not_allowed` have no test.
- No limit on `/readyz` (Φ7); limits per user (Φ6), and stricter ones for auth (Φ6) and
  the assistant (Φ10).
- The web's vehicles query sends `ids=a,b,c`. Φ4 moves it to one `ids` per vehicle, as
  `/v1/status` takes them (ADR 0017).
