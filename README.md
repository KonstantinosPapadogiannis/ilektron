# ilektron

[![ci](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml/badge.svg)](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![TypeScript strict](https://img.shields.io/badge/typescript-strict-3178C6)
![PostgreSQL 16 + PostGIS](https://img.shields.io/badge/postgres-16%20%2B%20PostGIS-336791)

Live EV charging data for all of Greece, and a charging planner for electric rental, leasing and car-sharing fleets.

A fleet picks a handover point, such as an airport or a port, and a car model. ilektron finds the compatible chargers around that point, works out how many minutes the charge takes with that model's own charging curve, and prices it with the operator's real OCPI tariff. Drivers get the same live data: every station registered in the Greek national charge point registry (ΜΥΦΑΗ), with its power, sockets, status and price.

![Every charging network registered in ΜΥΦΑΗ, with station counts and the most powerful chargers in Greece](docs/screenshots/networks.png)
<sub>The networks section running locally against the real API on 23 December 2026. Station counts come live from ΜΥΦΑΗ (4,343 stations at the 13:34 update), CC BY 4.0.</sub>

> **Status: in active development.** The data pipeline, the OCPI tariff engine and most of the public API run end to end. The home page is wired to the real API. The planner's own endpoints (vehicles, handover points, ranking) arrive in Φ4. Until then the planner shows its designed error state. See [Roadmap](#roadmap).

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
| ![English home page with the planner in its error state](docs/screenshots/home-en.jpg) | ![Approved design mockup of the planner with sample data](docs/screenshots/planner-mockup.jpg) |
| **English, live.** The planner's endpoints land in Φ4, so today it shows its error state, with a retry. | **Approved design mockup (16 Dec 2026), sample data, not live.** This is how the planner looks once Φ4 lands. |

<p>
  <img src="docs/screenshots/mobile-home.jpg" alt="Home page on a phone" width="260">
  &nbsp;
  <img src="docs/screenshots/mobile-networks.png" alt="Networks table on a phone" width="260">
  &nbsp;
  <img src="docs/screenshots/api-docs.png" alt="Interactive OpenAPI documentation" width="420">
</p>
<sub>Mobile at 390 px, and the OpenAPI documentation the API serves at <code>/api/v1/docs</code>.</sub>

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

**Public API v1 (FastAPI)**
- Stations near a point or in a bounding box, with keyset pagination. Also: a compact GeoJSON feed for the map with an `ETag`, station detail, tariffs, status history, network totals, search, data freshness and sources.
- Errors are RFC 9457 `problem+json` with a stable `code` field. The committed OpenAPI document generates the web client's TypeScript types. A snapshot test fails if the document drifts from the app.
- Per-client rate limits in Redis. Client IDs are HMAC'd, so no IP address is stored. Fixed windows: 300 reads/min, 120 computations/min, 5 enquiries/hour. The limiter fails open if Redis is down.
- Enquiries go through a required consent checkbox, a honeypot field and a signed, single-use time token. Each one is stored with its consent version and a retention date.

**Web (React 19)**
- The home page follows the approved design. All text sits in i18n files (EL/EN), with no stray strings.
- Every section has loading, empty and error states designed up front. Errors offer a retry.
- Accessibility is checked with axe and a keyboard Tab-walk script, plus touch target sizes and motion under `prefers-reduced-motion`. Focus is managed, and ARIA live regions announce changes.

## Architecture

```mermaid
flowchart LR
  myfah["ΜΥΦΑΗ<br/>OCPI 2.2 feeds"]
  subgraph stack["Docker Compose"]
    worker["worker<br/>APScheduler · conditional GET<br/>staged swap · status_events"]
    db[("PostgreSQL 16<br/>PostGIS · pgvector")]
    redis[("Redis<br/>rate limits · cache · form tokens")]
    api["api · FastAPI<br/>/api/v1 · OCPI tariff engine"]
    caddy["Caddy :8740"]
    osrm["OSRM (Greece, MLD)"]
  end
  web["Browser<br/>React 19 · TanStack Query"]

  myfah -->|every 5 min / hourly| worker --> db
  api --> db
  api --> redis
  web --> caddy
  caddy -->|/api| api
  caddy -->|/| vite["Vite dev server<br/>or static build"]
  api -. Φ4 .-> osrm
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

All routes live under `/api/v1`. The OpenAPI document is at `/api/v1/openapi.json` and the interactive docs at `/api/v1/docs`.

| Method | Path | What it returns |
|---|---|---|
| GET | `/v1/stations` | Stations near a point or in a bounding box, with filters and keyset pagination |
| GET | `/v1/stations/geo` | Compact GeoJSON for the map, with `ETag` |
| GET | `/v1/stations/summary` | National totals (cached for 60 s) |
| GET | `/v1/stations/{id}` | One station, its EVSEs and connectors, with staleness masking |
| GET | `/v1/stations/{id}/tariffs` | The OCPI tariffs that apply to it |
| GET | `/v1/stations/{id}/history` | Its status changes over time |
| POST | `/v1/cost/estimate` | Session cost from the OCPI tariff, line by line |
| GET | `/v1/networks` | Every network with its station count, DC count and top power |
| GET | `/v1/search` | Search over our own station and network data |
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

On startup the worker fetches both ΜΥΦΑΗ feeds once, then keeps them fresh on its schedule. `make sync-once` runs a single pass on demand.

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

At Φ3-T5 that is 172 Python unit tests, 106 integration tests and 199 web tests, all passing ([evidence](docs/evidence/f3-t5/)).

- Integration tests run against a separate database (`ilektron_test`) and Redis database 15. A test pins time through an injected clock dependency and never reads the wall clock.
- A snapshot test of the OpenAPI document catches unintended API changes. `make lint` fails if the generated TypeScript types are stale.
- Every new route has to declare its rate-limit policy, and a coverage test enforces it.
- pre-commit runs gitleaks, ruff and whitespace fixers. CI runs lint, type checks, unit tests, the web build and a gitleaks scan of the full history.
- Each task leaves its proof under [`docs/evidence/`](docs/evidence/): test output, live checks, screenshots.

## Repository layout

```
apps/web/              React 19 + Vite front end (i18n, CSS Modules, generated API types)
services/api/          FastAPI app: stations, networks, search, meta, cost, enquiries, rate limits
services/worker/       ΜΥΦΑΗ collector: OCPI parser, conditional GET, staged swap, retention
packages/py-common/    Settings, logging, problem+json, staleness rule
packages/py-db/        SQLAlchemy models and Alembic migrations, shared by api and worker
config/                Reviewed rules: network brands, exclusions
infra/                 Compose file, Postgres image, Caddy, OSRM and tiles scripts
design/                Approved mockup, reference screenshots, Playwright and axe scripts
docs/adr/              Architecture decision records
docs/evidence/         Proof for each completed task
```

## Design decisions

Every major choice is written down as an [architecture decision record](docs/adr/README.md). Some examples:

- [0002](docs/adr/0002-postgres-postgis-pgvector.md): one PostgreSQL for geodata, accounts, consent records and RAG vectors.
- [0006](docs/adr/0006-myfah-ingestion.md): ΜΥΦΑΗ ingestion with conditional GET and a staged swap, recording only real status transitions.
- [0012](docs/adr/0012-public-api-schema.md): keyset pagination, staleness masking and stable error codes.
- [0013](docs/adr/0013-tariff-engine-period-splitting.md): how the tariff engine splits periods and bills each dimension.
- [0015](docs/adr/0015-rate-limits-and-summary-cache.md): rate limits and the summary cache in Redis.
- [0016](docs/adr/0016-enquiries-consent-and-form-token.md): consent, honeypot and time token for enquiries, with no third parties.

## Data sources and licences

| Source | Used for | Licence |
|---|---|---|
| [ΜΥΦΑΗ](https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/), Greek Ministry of Infrastructure and Transport | Stations, connectors, live status, tariffs | CC BY 4.0. Each charge point operator is responsible for the accuracy of its own data. |
| © OpenStreetMap contributors, Protomaps | Basemap and routing graph | ODbL |
| Open EV Data | Vehicle specifications and charging curves (from Φ4) | MIT |
| Unsplash | Photography | [Unsplash License](https://unsplash.com/license) |

Network and car-maker logos belong to their owners. Each one appears only next to that network's real station data or that model's real specifications, and does not imply a partnership. Each file's origin is recorded in [`LOGOS.md`](LOGOS.md). The product shows no invented testimonials, statistics or customer logos.

## Roadmap

| Phase | Scope | State |
|---|---|---|
| Φ0 | Compose stack, API and worker skeleton, web shell, OSRM | Done |
| Φ1 | ΜΥΦΑΗ ingestion, status collector, staleness rule, stations API | Done |
| Φ2 | OCPI 2.2.1 tariff engine and cost estimate | Done |
| Φ3 | Public API v1: summary, networks, search, meta, rate limits, enquiries | In progress (T1–T5 done). Next: `/status?ids=` and `/networks/{slug}`, accent- and Greeklish-tolerant search, a one-query-per-endpoint test |
| Φ4 | Vehicles, OSRM travel times, handover ranking, route fit | Planned |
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
