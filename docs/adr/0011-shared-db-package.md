# 0011. One shared package for the schema: `packages/py-db`

Status: Accepted. Implemented in Φ1-T2.

## Context
The plan put the SQLAlchemy models and the Alembic migrations in
`services/api/ilektron_api/db/`. The worker writes most of those tables (the MYFAH
swap, status history, data quality) but does not depend on the API package, and it
should not: the API brings FastAPI, uvicorn, pgvector and the HTTP stack. Two ways
were on the table:

1. The worker depends on `ilektron-api` and imports `ilektron_api.db`.
2. The models go into `packages/py-common`.

## Decision
A third workspace package, `packages/py-db` (`ilektron_db`), holds the declarative
base, the models, the session helpers and the migrations (`packages/py-db/alembic.ini`).
The API and the worker both depend on it; `ilektron-common` stays without SQLAlchemy.
`make migrate` runs `alembic -c /app/packages/py-db/alembic.ini upgrade head` in the
API container, as before.

## Consequences
- The worker image carries SQLAlchemy, asyncpg, Alembic and GeoAlchemy2, not FastAPI.
- `ilektron-common` stays light: settings and logging only, usable by the MCP
  server and scripts without a database driver.
- One more package in the workspace: `uv sync --all-packages` locally, and a change
  in `packages/py-db` rebuilds both images.
- Rejected option 1: it couples the worker's deploys to API changes and makes the
  worker image pull the whole web stack for a set of table definitions.
- Rejected option 2: every consumer of `ilektron-common` would pull the ORM and the
  database driver, including code that never touches Postgres.
- Integration tests use `ilektron_db.testing`: a throwaway `ilektron_test` database
  on the stack's Postgres, migrated with the real scripts.
