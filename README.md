# ilektron

[![ci](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml/badge.svg)](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![TypeScript strict](https://img.shields.io/badge/typescript-strict-3178C6)
![PostgreSQL 16 + PostGIS](https://img.shields.io/badge/postgres-16%20%2B%20PostGIS-336791)

Live EV charging data for all of Greece, and a charging planner for electric rental, leasing and car-sharing fleets.

A fleet picks a handover point, such as an airport or a port, and a car model. ilektron finds the compatible chargers around that point, works out how many minutes the charge takes with that model's own charging curve, and prices it with the operator's real OCPI tariff. Drivers get the same live data: every station registered in the Greek national charge point registry (ΜΥΦΑΗ), with its power, sockets, status and price.

![Every charging network registered in ΜΥΦΑΗ, with station counts and the most powerful chargers in Greece](docs/screenshots/networks.png)
<sub>The networks section running locally against the real API on 23 December 2026. Station counts come live from ΜΥΦΑΗ (4,343 stations at the 13:34 update), CC BY 4.0.</sub>

> **Status: in active development.** The data pipeline, the OCPI tariff engine and the public API v1 run end to end (Φ0 to Φ3 are done). Φ4 is under way: the vehicle catalogue, the handover points, the ranking of chargers on OSRM roads and the handover plan are live, so the planner on the home page gives real plans. Route fit comes next. See [Roadmap](#roadmap).

---

## Contents

- [Screenshots](#screenshots)
- [What works today](#what-works-today)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Public API](#public-api)
- [Running it locally](#running-it-locally)
- [Testing and quality](#testing-and-quality)
- [Repository layout](#repository-layout)
- [Design decisions](#design-decisions)
- [Data sources and licences](#data-sources-and-licences)
- [Roadmap](#roadmap)
- [Copyright](#copyright)

## Screenshots

The UI is bilingual (Greek and English). Unless a caption says otherwise, these were captured from the running stack on 23 December 2026, and every number in them comes from live ΜΥΦΑΗ data.

| | |
|---|---|
| ![Drivers section with live counts of fast chargers and CCS2 sockets](docs/screenshots/drivers.jpg) | ![Contact form with a required consent checkbox](docs/screenshots/contact.jpg) |
| **For drivers.** Live counts of stations with chargers of 150 kW or more, stations with DC of 50 kW or more, and CCS2 sockets. | **Enquiries.** A required, unticked consent checkbox, a honeypot and a single-use time token. No third-party captcha. |
| ![English charging slip: six chargers near Athens International Airport for a Tesla Model Y, with the drive, connector and charging minutes of each, and a map](docs/screenshots/slip-en.jpg) | ![Approved design mockup of the planner with sample data](docs/screenshots/planner-mockup.jpg) |
| **English, live (24 Dec 2026).** The plan from Athens Airport for a Tesla Model Y, 20 → 80 %: the six chargers within 15 km that cost least in money and time, each with its drive from the point, connector and charging minutes. | **Approved design mockup (16 Dec 2026), sample data, not live.** The reference the page is built and compared against. |

<p>
  <img src="docs/screenshots/mobile-home.jpg" alt="Home page on a phone" width="300">
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-networks.png" alt="Networks table on a phone" width="300">
</p>
<sub>On a phone, at 390 px.</sub>

## What works today

**Data pipeline (worker)**
- Pulls both ΜΥΦΑΗ OCPI 2.2 feeds with conditional GET (`ETag` / `If-Modified-Since`): dynamic status every 5 minutes, static locations and tariffs every hour.
- Parses every record against the OCPI models and refuses a static feed that drops too many active locations at once. Then it swaps the data in one transaction: staging tables, a set-based upsert and an advisory lock. Readers never see half a feed.
- Writes a row to `status_events` only when a connector's status actually changes. The table is partitioned by month. A daily job creates the next partition ahead of time and drops months past the 13-month retention.
- Tracks a heartbeat per operator. If an operator stops reporting, its statuses are masked as stale. They are never shown as live.
- Matches stations to their networks through a reviewed rules file (`config/brands.yaml`).

**Tariff engine (M1)**
- An OCPI 2.2.1 tariff engine. It splits a session into periods by time of day, day of week, power and duration, and bills energy, time, parking and flat fees in each dimension's `step_size`.
- Applies `min_price` / `max_price` as session caps. When a connector has more than one current tariff, as DEI Blue's do, it prices each one and returns the range.
- Answers through `POST /v1/cost/estimate` with a line-by-line breakdown.

**Vehicle catalogue (Φ4)**
- 1,270 car models: [Open EV Data](https://github.com/KilowattApp/open-ev-data) at its last commit, pinned by SHA-256 (the project was archived in May 2025), plus 12 newer models from the makers' own brochures, each row with its URL.
- Cleaned on import: motorbikes, microcars, entries the source marks unfinished and impossible consumption figures are left out with a reason; an on-board charger figure above 22 kW, which is the battery size copied into the field, becomes empty rather than a guess ([ADR 0022](docs/adr/0022-vehicle-catalogue.md)).
- Many models in one call in the order asked, and search by name however it is typed: «ID.3», «id3» and «id 3» find the same car, «τέσλα» finds Tesla.

**Handover planner (M2, Φ4)**
- 10 handover points (5 airports, the ports of Piraeus and Rafina, Larissa Station in Athens, Syntagma and Glyfada) in [`config/handover_points.yaml`](config/handover_points.yaml), each coordinate taken from an OpenStreetMap element named in the file ([ADR 0025](docs/adr/0025-handover-points.md)).
- The chargers around a point, or around the driver, are ranked for one car model by a generalized cost: the operator's OCPI price, plus the time until the charge is done (the drive on OSRM roads, the wait, and the charge on that model's curve with losses), with each hour counted as €20 ([ADR 0026](docs/adr/0026-station-ranking.md)). If OSRM does not answer, the plan says so; there is no straight-line fallback.
- A car without DC figures is offered AC only, and the answer says why. No charging power is ever assumed ([ADR 0024](docs/adr/0024-planner-vehicle-search.md)).
- The slip shows each station's opening hours as groups of days, such as «Mon–Fri 08:00–21:00 · Sat 08:00–20:00» ([ADR 0027](docs/adr/0027-handover-plan.md)).

**Public API v1 (FastAPI)**
- Stations, most recently updated first, with keyset pagination and an available-now filter. Also: a compact GeoJSON feed for the map with an optional bounding box and an `ETag`, station detail, tariffs, status history, live status for many stations in one call, national and per-network totals, data freshness and sources. The station list also takes a point and a radius (`near`) or a box (`bbox`).
- Search by station name, address or city, with or without accents, in Greeklish and by the English names of Greek places: Μυτιλήνη, μυτιληνη, Mytilini and Mytilene find the same stations.
- At most one SQL statement per request, held by a test that counts them for every operation.
- Errors are RFC 9457 `problem+json` with a stable `code` field. The committed OpenAPI document generates the web client's TypeScript types. A snapshot test fails if the document drifts from the app.
- Per-client rate limits in Redis, approved at the close of Φ3: 300 reads/min, 120 computations/min, 5 enquiries/hour, in fixed windows. A client is one IPv4 address or one IPv6 /64, and its ID is HMAC'd, so no IP address is stored. The limiter fails open if Redis does not answer within 0.25 s.
- Enquiries go through a required consent checkbox, a honeypot field and a signed, single-use time token. Each one is stored with its consent version and a retention date.

**Web (React 19)**
- The home page follows the approved design. All text sits in i18n files (EL/EN), with no stray strings.
- Every section has loading, empty and error states designed up front. Errors offer a retry.
- Accessibility is checked with axe and a keyboard Tab-walk script, plus touch target sizes and motion under `prefers-reduced-motion`. Focus is managed, and ARIA live regions announce changes.

## Architecture

```mermaid
flowchart TB
  web["Browser<br/>React 19 · TanStack Query"]
  myfah["ΜΥΦΑΗ<br/>OCPI 2.2 feeds"]
  subgraph stack["Docker Compose"]
    caddy["Caddy :8740<br/>web app · /api proxy"]
    worker["worker<br/>conditional GET · staged swap"]
    api["api · FastAPI<br/>/api/v1 · tariff engine"]
    db[("PostgreSQL 16<br/>PostGIS · pgvector")]
    redis[("Redis<br/>limits · cache · tokens")]
    osrm["OSRM · Greece"]
  end
  web --> caddy -->|/api| api
  myfah -->|5 min / 1 h| worker --> db
  api --> db
  api --> redis
  api -->|rank| osrm
```

The services and ports, all bound to `127.0.0.1`:

| Service | Port | Role |
|---|---|---|
| Caddy | 8740 | Single origin: `/` to the web app, `/api` to the API, security headers and CSP |
| API | 8710 | FastAPI, `/api/v1`, `/healthz`, `/readyz` |
| Worker | 8713 | Scheduler and metrics |
| PostgreSQL | 5442 | PostGIS + pgvector in one image |
| Redis | 6389 | Rate limits, response cache, single-use tokens |
| Mailpit | 8725 / 1125 | Catches email in development |
| OSRM | 8714 | Self-hosted routing for Greece (`make routing`, optional) |
| Vite | 5273 | Web dev server behind Caddy |

## Tech stack

| Layer | Choices |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async, asyncpg), Alembic, APScheduler, redis-py |
| Data | PostgreSQL 16 with PostGIS and pgvector, Redis 7 |
| Web | React 19, TypeScript (strict), Vite, TanStack Query, React Router, react-i18next, CSS Modules with design tokens, MapLibre with a self-hosted PMTiles basemap |
| Infra | Docker Compose, Caddy, Mailpit, OSRM |
| Tooling | uv workspace, pnpm, ruff, mypy, pytest, Vitest and Testing Library, Playwright, openapi-typescript, gitleaks, pre-commit, GitHub Actions |

## Public API

All routes live under `/api/v1`. The OpenAPI document is at `/api/v1/openapi.json` and the interactive docs at `/api/v1/docs`. The web app and the API share one origin behind Caddy, so the API sends no CORS headers and a page of another origin cannot read its responses ([ADR 0021](docs/adr/0021-same-origin-no-cors.md)).

<img src="docs/screenshots/api-docs.png" alt="Interactive OpenAPI documentation served by the API" width="640">

| Method | Path | What it returns |
|---|---|---|
| GET | `/v1/stations` | Stations, most recently updated first, with an available-now filter and keyset pagination, near a point (`near=lon,lat`, `radius_km`) or in a box (`bbox`) |
| GET | `/v1/stations/geo` | Compact GeoJSON for the map, with an optional `bbox` and an `ETag` |
| GET | `/v1/stations/summary` | National totals (cached for 60 s) |
| GET | `/v1/stations/{id}` | One station, its EVSEs and connectors, with staleness masking |
| GET | `/v1/stations/{id}/tariffs` | The OCPI tariffs that apply to it |
| GET | `/v1/stations/{id}/history` | Its status changes over time |
| GET | `/v1/status?ids=` | Live status of up to 100 stations, `ids` repeated once per station, with `ETag` |
| POST | `/v1/cost/estimate` | Session cost from the OCPI tariff, line by line |
| POST | `/v1/stations/rank` | Charging options around a place for one car model, ranked by price, drive, wait and charge time on OSRM roads, with the reason in a sentence ([ADR 0026](docs/adr/0026-station-ranking.md)) |
| GET | `/v1/handover/points`, `/v1/handover/points/{id}` | Handover points with the chargers around them ([ADR 0025](docs/adr/0025-handover-points.md)) |
| POST | `/v1/handover/plan` | The ranking from a handover point or the driver's position, with each station's weekly hours and the range the charge adds ([ADR 0027](docs/adr/0027-handover-plan.md)) |
| GET | `/v1/networks` | Every network with its station count |
| GET | `/v1/networks/{slug}` | One network: EVSEs by live status, DC stations and top DC power, sockets, tariff coverage |
| GET | `/v1/vehicles?ids=`, `/v1/vehicles?query=` | Up to 100 car models in the order asked (`ids` repeated once per model, the unknown ones listed), or a search by name |
| GET | `/v1/vehicles/{id}` | One model: specs, DC curve and where they come from |
| GET | `/v1/search` | Stations by name, address or city, with or without accents, in Greeklish or English place names |
| GET | `/v1/meta`, `/v1/sync/status`, `/v1/sources` | API version, data freshness per feed, sources and licences |
| GET / POST | `/v1/enquiries/token`, `/v1/enquiries` | Time token, then the consented enquiry |
| GET | `/healthz`, `/readyz` | Liveness and readiness |

Every error looks like this:

```json
{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "code": "rate_limited"
}
```

A 429 also carries `Retry-After`.

## Running it locally

**Requirements:** Docker with Compose v2, [uv](https://docs.astral.sh/uv/), Node.js with [pnpm](https://pnpm.io/), and GNU Make.

```bash
make dev        # builds and starts the stack, applies migrations, starts Vite
# open http://127.0.0.1:8740/
```

On startup the worker fetches both ΜΥΦΑΗ feeds once, then keeps them fresh on its schedule. `make sync-once` runs a single pass on demand. It also imports the vehicle catalogue once on startup; `make vehicles` reruns the import (`ARGS=--details` lists every model left out).

**Configuration.** Settings use the `ILEKTRON_` prefix and are read from an env file *outside* the repository, by default `~/.config/ilektron/env` (`chmod 600`). `.env.example` lists the variables without values. The current features need no keys. Paid services (Anthropic, ElevenLabs) stay off until their own phase.

Other useful targets (`make help` lists them all):

| Target | What it does |
|---|---|
| `make up` / `make down` | Start or stop the stack (volumes kept) |
| `make migrate` | Apply Alembic migrations |
| `make routing` | Build the OSRM graph for Greece if missing, then start OSRM |
| `make tiles` | Extract the Greece PMTiles basemap |
| `make api-types` | Regenerate the web client's types from the OpenAPI document |
| `make logs` / `make ps` | Follow logs, stack status |

## Testing and quality

```bash
make lint       # ruff (lint and format), mypy, web typecheck, API types up to date
make test       # Python unit tests and web tests
make test-int   # integration tests against the running stack (real Postgres and Redis)
```

With the handover plan (Φ4-T4) that is 468 Python unit tests, 317 integration tests and 276 web tests, all passing ([evidence](docs/evidence/f4-t4/)).

- Integration tests run against a separate database (`ilektron_test`) and Redis database 15. A test pins time through an injected clock dependency and never reads the wall clock.
- A snapshot test of the OpenAPI document catches unintended API changes. `make lint` fails if the generated TypeScript types are stale.
- Every new route has to declare its rate-limit policy, and a coverage test enforces it.
- pre-commit runs gitleaks, ruff and whitespace fixers. CI runs lint, type checks, unit tests, the web build and a gitleaks scan of the full history.
- Each task leaves its proof under [`docs/evidence/`](docs/evidence/): test output, live checks, screenshots.

## Repository layout

```
apps/web/            React 19 + Vite front end, i18n, generated API types
services/api/        FastAPI app: stations, networks, search, cost, enquiries
services/worker/     ΜΥΦΑΗ collector: OCPI parser, staged swap, retention; vehicle import
packages/py-common/  Settings, logging, problem+json, staleness rule
packages/py-db/      Models and Alembic migrations, shared by api and worker
config/              Reviewed rules: network brands, exclusions, extra vehicle models
infra/               Compose, Postgres image, Caddy, OSRM and tiles scripts
design/              Approved mockup, reference shots, Playwright/axe scripts
docs/adr/            Architecture decision records
docs/evidence/       Proof for each completed task
```

## Design decisions

Every major choice is written down as an [architecture decision record](docs/adr/README.md). Some examples:

- [0002](docs/adr/0002-postgres-postgis-pgvector.md): one PostgreSQL for geodata, accounts, consent records and RAG vectors.
- [0006](docs/adr/0006-myfah-ingestion.md): ΜΥΦΑΗ ingestion with conditional GET and a staged swap, recording only real status transitions.
- [0012](docs/adr/0012-public-api-schema.md): keyset pagination, staleness masking and stable error codes.
- [0013](docs/adr/0013-tariff-engine-period-splitting.md): how the tariff engine splits periods and bills each dimension.
- [0015](docs/adr/0015-rate-limits-and-summary-cache.md): rate limits and the summary cache in Redis.
- [0016](docs/adr/0016-enquiries-consent-and-form-token.md): consent, honeypot and time token for enquiries, with no third parties.
- [0017](docs/adr/0017-live-status-and-network-detail.md): live status for many stations in one call, and the network detail.
- [0018](docs/adr/0018-search-fold-and-trigram-ranking.md): one folded search key for accents, case and Greeklish, ranked by trigrams.
- [0019](docs/adr/0019-one-statement-per-request.md): one SQL statement per request, held by a test.
- [0020](docs/adr/0020-english-place-names-in-search.md): English names of Greek places in search.
- [0021](docs/adr/0021-same-origin-no-cors.md): one origin behind Caddy, so no CORS middleware.
- [0022](docs/adr/0022-vehicle-catalogue.md): the vehicle catalogue, Open EV Data at a pinned commit plus an extra file of newer models.
- [0023](docs/adr/0023-vehicle-corrections.md): the makers' own figures over the source's wrong ones, and what counts as an estimated curve.
- [0026](docs/adr/0026-station-ranking.md): one generalized cost for every charging option, on OSRM roads, with no assumed power.
- [0027](docs/adr/0027-handover-plan.md): the handover plan, each station's week and the live charging slip.

## Data sources and licences

| Source | Used for | Licence |
|---|---|---|
| [ΜΥΦΑΗ](https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/), Greek Ministry of Infrastructure and Transport | Stations, connectors, live status, tariffs | CC BY 4.0. Each charge point operator is responsible for the accuracy of its own data. |
| © OpenStreetMap contributors, Protomaps | Basemap and routing graph | ODbL |
| [Open EV Data](https://github.com/KilowattApp/open-ev-data), at commit `32d7dc5` (catalogue up to 04/2025) | Vehicle specifications and DC charging curves | MIT License with Attribution Requirement, © 2024 Tijs Teulings |
| The makers' official brochures, spec sheets and press releases | 12 models Open EV Data lacks, and corrections to its rows; each URL is in [`config/vehicles_extra.yaml`](config/vehicles_extra.yaml) or [`config/vehicles_corrections.yaml`](config/vehicles_corrections.yaml) | Specifications cited with their source |
| Unsplash | Photography | [Unsplash License](https://unsplash.com/license) |

Network and car-maker logos belong to their owners. Each one appears only next to that network's real station data or that model's real specifications, and does not imply a partnership. Each file's origin is recorded in [`LOGOS.md`](LOGOS.md). The product shows no invented testimonials, statistics or customer logos.

## Roadmap

| Phase | Scope | State |
|---|---|---|
| Φ0 | Compose stack, API and worker skeleton, web shell, OSRM | Done |
| Φ1 | ΜΥΦΑΗ ingestion, status collector, staleness rule, stations API | Done |
| Φ2 | OCPI 2.2.1 tariff engine and cost estimate | Done |
| Φ3 | Public API v1: summary, networks, search, meta, rate limits, enquiries | Done: 16 operations under `/api/v1` plus the health checks, `problem+json` codes, `ETag` and 304, keyset pagination, generated TypeScript types, search with or without accents and in Greeklish or English, consented enquiries, at most one SQL statement per request ([evidence](docs/evidence/f3-close/)). Stations near a point or in a box moved to Φ4 |
| Φ4 | Vehicles, OSRM travel times, handover ranking, route fit; stations near a point or in a box | In progress: done are the vehicle catalogue ([evidence](docs/evidence/f4-t1/)), the handover points ([evidence](docs/evidence/f4-t2/)), the ranking on OSRM roads with stations near a point or in a box ([evidence](docs/evidence/f4-t3/)), and the handover plan with the live charging slip ([evidence](docs/evidence/f4-t4/)); route fit next |
| Φ5 | Public front end: home page (done), map, station page, network pages | Partly done |
| Φ6 | Accounts with passkeys and Google sign-in | Planned |
| Φ7 | Cookie consent and legal pages | Planned |
| Φ8 | Knowledge base from official sources only: retrieval, golden set, evaluation | Planned |
| Φ9 | MCP server, with the same tools for Claude Desktop and Claude Code | Planned |
| Φ10 | AI assistant with citations and tool use, with cost caps | Planned |
| Φ11 | Return settlement quotes and company fleet quota | Planned |
| Φ12 | Hardening and end-to-end checks | Planned |

## Copyright

© 2026 Konstantinos Papadogiannis. All rights reserved.

The source is published so it can be read and reviewed. No licence is granted to copy, modify or distribute it. Third-party data, logos and photos keep their own licences, listed above.
