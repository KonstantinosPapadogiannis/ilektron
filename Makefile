# Ilektron: one entry point for the dev loop. Every target here works today;
# targets for later phases (sync-once, eval, e2e, demo-offline) arrive with them.
SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c
COMPOSE := docker compose -f infra/compose.yaml
UV := uv
WEB := pnpm --dir apps/web

.PHONY: help dev up down logs ps migrate test test-int lint fmt typecheck ports-check web web-build routing tiles sync-once vehicles handover-points handover-points-check api-types api-types-check

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

ports-check: ## Fail if a port of our block is taken by something else
	@infra/scripts/check-ports.sh

up: ports-check ## Build and start the stack (db, redis, mailpit, api, worker, caddy)
	$(COMPOSE) up -d --build --wait db redis mailpit api worker caddy

down: ## Stop the stack (volumes kept)
	$(COMPOSE) --profile routing down

routing: ## Build the OSRM graph if missing, then start OSRM on :8714
	@test -f data/osrm/greece-latest.osrm.properties || infra/osrm/prepare.sh
	$(COMPOSE) --profile routing up -d --wait osrm

tiles: ## Extract the Greece basemap (PMTiles) into data/tiles if missing
	@test -e data/tiles/greece.pmtiles || infra/tiles/fetch.sh

logs: ## Follow logs
	$(COMPOSE) logs -f --tail=100

ps: ## Stack status
	$(COMPOSE) ps

migrate: ## Apply Alembic migrations
	$(COMPOSE) exec -T api alembic -c /app/packages/py-db/alembic.ini upgrade head

sync-once: ## One conditional-GET pass of both MYFAH feeds against the running stack
	$(UV) run python -m ilektron_worker.collector.sync_once

vehicles: ## Import Open EV Data (pinned, with config/vehicles_corrections.yaml) and config/vehicles_extra.yaml; ARGS=--details lists what was left out
	$(UV) run python -m ilektron_worker.vehicles_import $(ARGS)

handover-points: ## Load config/handover_points.yaml into the database (the worker also does on startup)
	$(UV) run python -m ilektron_worker.handover_points $(ARGS)

handover-points-check: ## Check config/handover_points.yaml against the OSM extract in data/osrm; ARGS="--compare FILE"
	$(UV) run --no-project --with osmium==4.4.0 --with pyyaml==6.0.3 python -I infra/scripts/handover_points_osm.py $(ARGS)

dev: up migrate ## Stack + migrations + Vite on :5273
	$(WEB) dev

web: ## Vite dev server only
	$(WEB) dev

web-build: ## Typecheck and build the web app
	$(WEB) build

test: ## Unit tests (Python + web)
	$(UV) run pytest -m "not integration" -q
	$(WEB) test --run

test-int: ## Integration tests against the running stack
	$(UV) run pytest -m integration -q

lint: api-types-check ## ruff + mypy + web typecheck + API types up to date
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy
	$(WEB) typecheck

api-types: ## Regenerate the web client's API types from the API's OpenAPI document
	$(UV) run python -m ilektron_api.openapi_export apps/web/src/lib/api/openapi.json
	$(WEB) api-types

# The OpenAPI file itself is checked by test_openapi_snapshot; this checks the types made from it.
api-types-check: ## Fail if schema.d.ts was not regenerated from the committed openapi.json
	@tmp=$$(mktemp --suffix=.d.ts); trap 'rm -f "$$tmp"' EXIT; \
	$(WEB) exec openapi-typescript src/lib/api/openapi.json -o "$$tmp" >/dev/null; \
	diff -u apps/web/src/lib/api/schema.d.ts "$$tmp" || { echo "schema.d.ts is out of date: run make api-types" >&2; exit 1; }

fmt: ## Format Python
	$(UV) run ruff format .
	$(UV) run ruff check --fix .
