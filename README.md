# ilektron

[![ci](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml/badge.svg)](https://github.com/KonstantinosPapadogiannis/ilektron/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![TypeScript strict](https://img.shields.io/badge/typescript-strict-3178C6)
![PostgreSQL 16 + PostGIS](https://img.shields.io/badge/postgres-16%20%2B%20PostGIS-336791)

Live EV charging data for all of Greece, and a charging planner for electric rental, leasing and car-sharing fleets.

A fleet picks a handover point, such as an airport or a port, and a car model. ilektron finds the compatible chargers around that point, works out how many minutes the charge takes with that model's own charging curve, and prices it with the operator's real OCPI tariff. Drivers get the same live data: every station registered in the Greek national charge point registry (ΜΥΦΑΗ), with its power, sockets, status and price.

![The ilektron home page in Greek: the headline (in the site's English «Handover at 14:00 at the airport. Where does it charge first?»), the planner with a handover point, a car model and the battery now and at handover, and a sticker with the live count of 4,345 charging stations from ΜΥΦΑΗ](docs/screenshots/home-fold.jpg)
<sub>The first screen of the home page, in Greek at 1440 px, running locally on 24 December 2026. The planner asks for a handover point, a car model, the battery now and the target. The sticker counts every station in ΜΥΦΑΗ at that moment (4,345, CC BY 4.0). Photo: Unsplash.</sub>

> **Status: in active development.** The data pipeline, the OCPI tariff engine and the public API v1 run end to end (Φ0 to Φ3 are done). Φ4 is done too: the vehicle catalogue, the handover points, the ranking of chargers on OSRM roads, the handover plan behind the planner on the home page, and the route fit (M3) in the API. In Φ4β, the plan and the fit carry the forecast at the charge from MET Norway, and the live slip shows it as a badge, with advice for the cold and the heat. See [Roadmap](#roadmap).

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

The home page from top to bottom, in the order a visitor scrolls it. The shots were taken from the running stack on 24 December 2026 at about 22:07 Athens time. Each one is in Greek at 1440 px unless its caption says otherwise. Nothing is staged:
- station counts, statuses and power are ΜΥΦΑΗ data from the 22:02 update;
- the plan is the one the page computes on load, and its forecast comes from MET Norway;
- the car figures come from the vehicle catalogue.

The design follows the mockup approved on 16 December 2026. How the shots were made, and how to make them again, is in [`docs/screenshots/README.md`](docs/screenshots/README.md).

### 1. Charging slip

![Charging slip: a yellow summary card for a Tesla Model Y Long Range AWD Launch Series handed over at Athens International Airport, charging 20 → 80 %, 45 kWh, +269 km, with the forecast at station 1 below it (11 °C at 22:00, forecast issued 19:14, weather data from MET Norway); six ranked chargers with network logo, distance from the point, connector, power, opening hours and charging minutes; and a map with the six numbered stops](docs/screenshots/home-slip.jpg)

The answer to the planner, worked out when the page loads. In this shot the car is a Tesla Model Y Long Range AWD Launch Series, handed over at Athens International Airport and charged from 20 % to 80 %. That is 45 kWh, or about 269 km of range.

The slip checked 203 stations within 15 km and lists the six that cost least. Each charger's cost is its OCPI price plus the time until the charge is done: the drive on OSRM roads, the wait, and the charge on this model's own curve, with each hour counted as €20. Each row shows:
- the network;
- the distance from the point, with a link to directions;
- the connector and its power;
- the opening hours;
- the charging minutes.

The top pick here is a 300 kW CCS2 charger 3.2 km from the point, at 16 minutes. Stations that do not show as free right now, or that publish no price, go to the bottom of the list. The map numbers the same six stops.

Under the summary is the forecast at the first station for the time the car gets there: 11 °C at 22:00, from a forecast MET Norway issued at 19:14. At that temperature the slip gives no advice. When the degree shown is 5 °C or lower, or 35 °C or higher, a panel says that charging may take longer and that the minutes on the slip don't account for the cold or the heat. It then lists what to do before the handover: warm or cool the cabin while the car is plugged in, and in the cold, set the station in the car's navigation so the battery warms up on the way, if the model supports it.

### 2. Handover points

![Handover points board under an aerial photo of Piraeus: ten points, including Athens and Thessaloniki airports, the ports of Piraeus and Rafina, Larissa Station, Syntagma and Glyfada, each with split-flap counters of chargers, DC chargers and DC chargers of 50 kW or more within 10 km, and a Plan button](docs/screenshots/home-points.jpg)

The ten points where most pick-ups happen: five airports, the ports of Piraeus and Rafina, Larissa Station, Syntagma and Glyfada. Each point's coordinates come from a named OpenStreetMap element. Next to each point, a split-flap board counts the chargers within 10 km in three columns: all of them, those with DC, and those with DC of 50 kW or more. The Piraeus port row, for example, reads 315, 98 and 58. **Plan** makes the charging plan from that point.

### 3. Fleet models

![Fleet models: the headline «Every model charges differently», a comparison sentence (Tesla Model Y 19 minutes against Dacia Spring Electric 45 minutes on the same 150 kW charger), and a table of twelve models with maker logo, battery, maximum DC power, a DC curve sparkline (dashed where the curve is estimated) and the minutes and range for 20 → 80 % at 150 kW](docs/screenshots/home-fleet.jpg)

The same 20 → 80 % session at a 150 kW charger, worked out for every car in the fleet:
- a Tesla Model Y takes 19 minutes;
- a Dacia Spring Electric 45 takes 45 minutes, because it accepts no more than 30 kW.

Each row shows the battery, the maximum DC power, the DC curve and the result. A dashed curve, labelled «estimated curve», was not read off a chart from the maker. It was fitted to the maker's peak power and charging time, or it comes from a formula ([ADR 0023](docs/adr/0023-vehicle-corrections.md)). The list holds the 23 models whose figures were checked against the maker's spec sheet; 12 show until **All models** is pressed.

### 4. Charging networks

![Every network on one map: the largest charging networks in Greece by station count, with official logos and bars (DEI Blue 1,055, nrg 894, Protergia 502, Joltie 428, Blink 307 and more), the 30 smaller networks listed by name, a data stamp «ΜΥΦΑΗ data, last updated 24 December 2026, 22:02, 4,345 stations», and the five most powerful chargers in Greece at 500 kW](docs/screenshots/home-networks.png)

Every network registered in ΜΥΦΑΗ, by number of stations. The twelve largest have a bar each, and the 30 smaller ones are listed by name below. The stamp gives the time of the last ΜΥΦΑΗ update and the national total. On the left are the most powerful chargers in Greece right now, at 500 kW each.

Each logo appears only next to that network's real station data. Its source is recorded in [`LOGOS.md`](LOGOS.md).

### 5. For drivers

![For drivers: the headline «The driver knows where to charge before setting off», two paragraphs about the slip and the one-tap route, three live counts (205 stations with a charger of 150 kW or more, 889 stations with DC from 50 kW, 2,404 CCS2 sockets across the country) and a photo of a driver next to a charging Volkswagen ID.4](docs/screenshots/home-drivers.jpg)

What the driver gets with the keys: the slip, with the station, the socket that fits the car, the distance and the charging minutes. One tap opens the route in the phone's maps. The three counts are live ΜΥΦΑΗ figures for the whole country:
- 205 stations with a charger of 150 kW or more;
- 889 stations with DC from 50 kW;
- 2,404 CCS2 sockets.

### 6. Contact

![Contact form «Tell us about your fleet»: full name, company, email, optional phone, the number of EVs in the fleet as four choices (1–10, 11–50, 51–200, 200+), optional handover points, an unticked consent checkbox that links to the privacy note, and a Send button, next to a photo of a yellow taxi in central Athens](docs/screenshots/home-contact.jpg)

The enquiry form for fleets. The consent checkbox is required and starts unticked, and it states how long the details are kept: 12 months, only to reply. Bots are stopped by a hidden honeypot field and a signed, single-use time token, with no third-party captcha. Each enquiry is stored with its consent version and a deletion date.

### 7. Footer

![Footer on black: the ilektron logo, links grouped as Product, Who it is for and Data, the data credits (ΜΥΦΑΗ CC BY 4.0, Open EV Data MIT, OpenStreetMap ODbL, Protomaps), a note that each charger's status is what its operator reports, and a note that network and maker names and logos belong to their owners](docs/screenshots/home-footer.png)

The data credits that every page carries:
- ΜΥΦΑΗ, CC BY 4.0, with the operators responsible for their own data;
- Open EV Data, MIT;
- OpenStreetMap, ODbL, and Protomaps.

There is also a reminder that a charger's status is what its operator last reported, and a note that the network and maker names and logos belong to their owners and imply no partnership.

### English

| | |
|---|---|
| ![The first screen in English: «Handover at 14:00 at the airport. Where does it charge first?», the planner with Athens International Airport and a Tesla Model Y, and the sticker «4,345 charging stations across Greece, live from MYFAH»](docs/screenshots/en-fold.jpg) | ![The charging slip in English, with the forecast at station 1 under the summary, the same six chargers near Athens International Airport, «Our pick» on the first, and place names on the map in both Latin and Greek script](docs/screenshots/en-slip.jpg) |
| **First screen.** Every string comes from the i18n files, and `/en` serves the English page. | **The same plan in English.** Units and numbers follow the language (3.2 km, €20), and the basemap labels places in both scripts. |

### On a phone

The same page at 390 px wide (one phone screen each, at 2× pixel density).

| | | |
|---|---|---|
| <img src="docs/screenshots/mobile-fold.jpg" alt="Phone: the header with the language switch, the photo with the 4,345 stations sticker, and the headline" width="250"> | <img src="docs/screenshots/mobile-plan.jpg" alt="Phone: the charging slip, with the yellow summary on top, the forecast at station 1 under it, and the first ranked charger below" width="250"> | <img src="docs/screenshots/mobile-map.jpg" alt="Phone: the last ranked charger and the map of the six stops" width="250"> |
| **First screen.** The photo and sticker move above the headline. | **Slip.** The summary and the forecast sit above the list. | **Map.** It comes after the list. |
| <img src="docs/screenshots/mobile-points.jpg" alt="Phone: the handover points board on black, with chargers per point and a Plan button" width="250"> | <img src="docs/screenshots/mobile-fleet.jpg" alt="Phone: fleet rows with maker logo, DC curve and minutes for 20 to 80 percent" width="250"> | <img src="docs/screenshots/mobile-networks.jpg" alt="Phone: the networks section with the data stamp and the top of the network table" width="250"> |
| **Handover points.** Only the chargers column stays at this width. | **Fleet.** Each row keeps its curve and its minutes. | **Networks.** The stamp comes before the table. |

<details>
<summary><strong>The whole page in one image</strong> (Greek, 1440 px scaled to 720)</summary>

![The whole ilektron home page from header to footer: hero and planner, charging slip, handover points, fleet models, networks, drivers, contact and footer](docs/screenshots/home-full.jpg)

</details>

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

**Route fit (M3, Φ4)**
- `POST /v1/itineraries/fit` answers whether a car reaches a destination on its charge. The route comes from OSRM, and the energy is exact decimal arithmetic. The safety margin (15 %) and the lowest state of charge (10 %) are stated assumptions in [`config/fit.yaml`](config/fit.yaml), a request may change them, and the answer repeats the values it used.
- When the charge falls short, it ranks stops with the handover ranking. Each stop is within 3 km of the road before the car's reach, the width AFIR uses for a station on the road (Regulation (EU) 2023/1804, Art. 2(3)(a)). A stop after which the rest of the route fits comes first ([ADR 0028](docs/adr/0028-itinerary-fit.md)).
- A route that needs a ferry, such as Piraeus to Heraklion, ends at the port, with a note that the ferry and the drive after it are not counted. The endpoint has no screen yet; that needs an approved mockup.

**Weather at the charge (M19 stage 1, Φ4β)**
- The plan and the fit carry the forecast air temperature where and when the car charges. In the plan that is the first option at its arrival time; in the fit, the first stop. The source is MET Norway Locationforecast 2.0. The API credits it as «Data from MET Norway» and the badge as «Weather data: MET Norway».
- It is qualitative only: a cold or hot band with advice, such as preconditioning the battery before a cold DC charge. No charging time or price changes, because no maker publishes a curve per temperature. The band limits, 5 °C and 35 °C, were approved on 24 December 2026. They apply to the whole degree the badge shows, rounded half away from zero, so 34.5 °C shows as 35 °C and counts as hot ([ADR 0029](docs/adr/0029-weather-at-the-charge.md)).
- The live slip shows the forecast as a badge under its summary. The badge gives the temperature at station 1 with its time, when MET issued the forecast, and the credit, linked to MET's licence, with no logo. In the cold or the heat, a panel adds the advice. When MET does not answer, a dashed box says that the forecast is unavailable and that the plan does not depend on it. The badge follows the approved mockup in [`design/mockup-weather/`](design/mockup-weather/) ([evidence](docs/evidence/phi4b-weather-t3/)).
- MET's terms are kept:
  - the coordinates are rounded to about 1 km;
  - `Expires` and `If-Modified-Since` are honoured, with a cache in Redis;
  - a place is asked about at most once every 3 hours.

  When MET does not answer, the weather is marked unavailable and the plan is unchanged.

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
  met["MET Norway<br/>Locationforecast 2.0"]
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
  api -->|rank · route| osrm
  api -->|forecast, ≤ 1 per place per 3 h| met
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

![The interactive OpenAPI docs at /api/v1/docs, showing the vehicles, handover and itineraries operations](docs/screenshots/api-docs.png)
<sub>The planner's own operations in the interactive docs (Swagger UI), served by the API itself.</sub>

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
| POST | `/v1/handover/plan` | The ranking from a handover point or the driver's position, with each station's weekly hours, the range the charge adds, and the weather at the first option ([ADR 0027](docs/adr/0027-handover-plan.md), [ADR 0029](docs/adr/0029-weather-at-the-charge.md)) |
| POST | `/v1/itineraries/fit` | Whether a car reaches a destination on its charge; if not, ranked stops along a 3 km corridor, with the weather at the first; a route with a ferry ends at the port ([ADR 0028](docs/adr/0028-itinerary-fit.md)) |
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

With the weather badge on the slip (Φ4β-T3) that is 534 Python unit tests, 342 integration tests and 304 web tests, all passing ([evidence](docs/evidence/phi4b-weather-t3/)).

- Integration tests run against a separate database (`ilektron_test`) and Redis database 15. A test pins time through an injected clock dependency and never reads the wall clock.
- A snapshot test of the OpenAPI document catches unintended API changes. `make lint` fails if the generated TypeScript types are stale.
- Every new route has to declare its rate-limit policy, and a coverage test enforces it.
- pre-commit runs gitleaks, ruff and whitespace fixers. CI runs lint, type checks, unit tests, the web build and a gitleaks scan of the full history.
- Each task leaves its proof under [`docs/evidence/`](docs/evidence/): test output, live checks, screenshots.

## Repository layout

```
apps/web/            React 19 + Vite front end, i18n, generated API types
services/api/        FastAPI app: stations, networks, search, cost, ranking, handover, fit, weather, enquiries
services/worker/     ΜΥΦΑΗ collector: OCPI parser, staged swap, retention; vehicle import
packages/py-common/  Settings, logging, problem+json, staleness rule
packages/py-db/      Models and Alembic migrations, shared by api and worker
config/              Reviewed rules: network brands, exclusions, extra vehicle models, handover points, ranking, fit and weather settings
infra/               Compose, Postgres image, Caddy, OSRM and tiles scripts
design/              Approved mockup, reference shots, Playwright/axe scripts
docs/adr/            Architecture decision records
docs/evidence/       Proof for each completed task
docs/screenshots/    The images in this README, and how they were made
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
- [0024](docs/adr/0024-planner-vehicle-search.md): the planner's model search, and AC only for a car without DC figures.
- [0025](docs/adr/0025-handover-points.md): the handover points, each one an OpenStreetMap element.
- [0026](docs/adr/0026-station-ranking.md): one generalized cost for every charging option, on OSRM roads, with no assumed power.
- [0027](docs/adr/0027-handover-plan.md): the handover plan, each station's week and the live charging slip.
- [0028](docs/adr/0028-itinerary-fit.md): the route fit, stops in a 3 km AFIR corridor, and a ferry that ends the route at the port.
- [0029](docs/adr/0029-weather-at-the-charge.md): the forecast at the charge from MET Norway, qualitative only, within MET's terms, and its badge on the slip.

## Data sources and licences

| Source | Used for | Licence |
|---|---|---|
| [ΜΥΦΑΗ](https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/), Greek Ministry of Infrastructure and Transport | Stations, connectors, live status, tariffs | CC BY 4.0. Each charge point operator is responsible for the accuracy of its own data. |
| © OpenStreetMap contributors, Protomaps | Basemap and routing graph | ODbL |
| [Open EV Data](https://github.com/KilowattApp/open-ev-data), at commit `32d7dc5` (catalogue up to 04/2025) | Vehicle specifications and DC charging curves | MIT License with Attribution Requirement, © 2024 Tijs Teulings |
| The makers' official brochures, spec sheets and press releases | 12 models Open EV Data lacks, and corrections to its rows; each URL is in [`config/vehicles_extra.yaml`](config/vehicles_extra.yaml) or [`config/vehicles_corrections.yaml`](config/vehicles_corrections.yaml) | Specifications cited with their source |
| [MET Norway](https://api.met.no/weatherapi/locationforecast/2.0/documentation), Locationforecast 2.0 | The forecast temperature at the charge | [CC BY 4.0 and NLOD 2.0](https://api.met.no/doc/License): «Data from MET Norway» |
| Unsplash | Photography | [Unsplash License](https://unsplash.com/license) |

Network and car-maker logos belong to their owners. Each one appears only next to that network's real station data or that model's real specifications, and does not imply a partnership. Each file's origin is recorded in [`LOGOS.md`](LOGOS.md). The product shows no invented testimonials, statistics or customer logos.

## Roadmap

| Phase | Scope | State |
|---|---|---|
| Φ0 | Compose stack, API and worker skeleton, web shell, OSRM | Done |
| Φ1 | ΜΥΦΑΗ ingestion, status collector, staleness rule, stations API | Done |
| Φ2 | OCPI 2.2.1 tariff engine and cost estimate | Done |
| Φ3 | Public API v1: summary, networks, search, meta, rate limits, enquiries | Done: 16 operations under `/api/v1` plus the health checks, `problem+json` codes, `ETag` and 304, keyset pagination, generated TypeScript types, search with or without accents and in Greeklish or English, consented enquiries, at most one SQL statement per request ([evidence](docs/evidence/f3-close/)). Stations near a point or in a box moved to Φ4 |
| Φ4 | Vehicles, OSRM travel times, handover ranking, route fit; stations near a point or in a box | Done: the vehicle catalogue ([evidence](docs/evidence/f4-t1/)), the handover points ([evidence](docs/evidence/f4-t2/)), the ranking on OSRM roads with stations near a point or in a box ([evidence](docs/evidence/f4-t3/)), the handover plan with the live charging slip ([evidence](docs/evidence/f4-t4/)) and the route fit in the API ([evidence](docs/evidence/f4-t5/)) |
| Φ4β | Weather at the charge (M19), qualitative first | Stage 1 is live on the slip: the forecast from MET Norway in the plan and the fit ([evidence](docs/evidence/phi4b-weather/)), the badge's mockup, approved on 24 December 2026 ([`design/mockup-weather/`](design/mockup-weather/)), and the badge on the live slip ([evidence](docs/evidence/phi4b-weather-t3/)). Still to come: the badge on the handover point's page, with that page in Φ5, and the «sample» label for a stored forecast, with the offline mode. Stage 2, which would change charging times and consumption, waits for research into published fleet data |
| Φ5 | Public front end: home page (done), map, station page, network pages | Partly done. The map, the station page and the handover point page have a mockup over all 4,345 published stations, waiting for approval ([`design/mockup-map-station/`](design/mockup-map-station/), [evidence](docs/evidence/f5-t1/)) |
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
