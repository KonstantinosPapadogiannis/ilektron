# Architecture decision records

One file per decision, numbered in order. Format: context, decision, consequences.
Status is `Proposed` until the phase that implements it lands, then `Accepted`;
a replaced decision becomes `Superseded by NNNN` and stays in place.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-monorepo.md) | One monorepo: uv workspace + pnpm web app | Accepted |
| [0002](0002-postgres-postgis-pgvector.md) | PostgreSQL 16 with PostGIS and pgvector in one image | Accepted |
| [0003](0003-pmtiles-basemap.md) | Self-hosted PMTiles basemap with MapLibre | Accepted (extract), style in Φ5 |
| [0004](0004-osrm-routing-and-geocoding.md) | Self-hosted OSRM (MLD); geocoding on our own data | Accepted |
| [0005](0005-css-modules.md) | CSS Modules with global tokens, no Tailwind | Accepted |
| [0006](0006-myfah-ingestion.md) | ΜΥΦΑΗ ingestion: conditional GET, staged swap, transitions only | Accepted |
| [0007](0007-anthropic-models-and-cost-caps.md) | Anthropic models and cost caps | Proposed |
| [0008](0008-ocpi-step-size.md) | OCPI `step_size` rounding | Accepted |
| [0009](0009-quota-ceil.md) | Fleet quota rounds up (`ceil`) | Proposed |
| [0010](0010-mcp-personal-tokens.md) | MCP auth with personal access tokens | Proposed |
| [0011](0011-shared-db-package.md) | Models and migrations in a shared `packages/py-db` | Accepted |
| [0012](0012-public-api-schema.md) | Public API schema: pagination, staleness masking, errors | Accepted |
| [0013](0013-tariff-engine-period-splitting.md) | Tariff engine: period splitting and dimension billing | Accepted |
| [0014](0014-tariff-min-max-price-caps.md) | `min_price`/`max_price` as tariff-level session caps | Accepted |
| [0015](0015-rate-limits-and-summary-cache.md) | Rate limits and the summary cache in Redis | Accepted; values approved 23/12/2026 |
| [0016](0016-enquiries-consent-and-form-token.md) | Enquiries: consent, honeypot, time token and rate limit | Accepted; wording, retention and limit approved 23/12/2026 |
| [0017](0017-live-status-and-network-detail.md) | Live status for many stations, and the network detail | Accepted |
| [0018](0018-search-fold-and-trigram-ranking.md) | Station search: one folded key and trigram ranking | Accepted |
| [0019](0019-one-statement-per-request.md) | One SQL statement per request, held by a test | Accepted |
| [0020](0020-english-place-names-in-search.md) | Station search: English names of Greek places | Accepted |
| [0021](0021-same-origin-no-cors.md) | One origin, no CORS middleware | Accepted |
| [0022](0022-vehicle-catalogue.md) | The vehicle catalogue: Open EV Data at a pinned commit, and an extra file | Accepted; N7, OBC rule and extra rows approved 23/12/2026 |
| [0023](0023-vehicle-corrections.md) | Vehicle corrections: the makers' figures over Open EV Data | Accepted; Audi sample and rules approved 24/12/2026 |
| [0024](0024-planner-vehicle-search.md) | The planner's vehicle search: the whole catalogue in one field | Accepted; search mockup and no-DC copy approved 24/12/2026 |
| [0025](0025-handover-points.md) | Handover points: OpenStreetMap elements in a file, counted in one query | Accepted |
| [0026](0026-station-ranking.md) | Station ranking (M2): a generalized cost on OSRM roads, and near on the station list | Accepted; explanation wording other than the brief's sentence pending approval |
| [0027](0027-handover-plan.md) | The handover plan (M2): the rank from a point, each station's week, and the live slip | Accepted; slip copy, hours tag and tag removal approved 24/12/2026 |
| [0028](0028-itinerary-fit.md) | The route fit (M3): energy for a route, stops along a 3 km AFIR corridor, a ferry ends at the port | Accepted for the API; ferry note copy and stop SoC 80 % approved 24/12/2026 |
| [0029](0029-weather-at-the-charge.md) | Weather at the charge (M19 stage 1): MET Norway `compact`, Redis until Expires and never twice in 3 h, qualitative advice, the badge on the slip | Accepted; band limits on the shown degree, the heat's advice and the badge's copy approved 24/12/2026 |
| [0030](0030-tariff-amounts-in-cents.md) | Tariff amounts: exact inside the engine (`Fraction`), in cents at its output: net, total, VAT as their difference, lines that add up to the net | Accepted |
| [0031](0031-n1-at-night.md) | The N1 rule at night: stale if never changed or quiet since before 21:00, the two hours before the last 23:00 | Accepted; option A approved 25/12/2026 |
| [0032](0032-connectors-with-several-tariffs.md) | A connector with several tariffs: the estimate is the dearest for the session, the alternatives run from the cheapest, and the collector links a repeated tariff once | Accepted; option A approved 25/12/2026 |
| [0033](0033-position-and-address-doubts.md) | A wrong pin or a wrong address: a hand-checked list kept as open data quality issues, a note on the station, a wrong pin out of every automatic pick, the note lifting when the feed changes | Accepted; option A without the emails, and both note texts, approved 25/12/2026 |
