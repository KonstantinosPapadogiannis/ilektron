# 0002. PostgreSQL 16 with PostGIS and pgvector

Status: Accepted (2026-12-16)

## Context
We need geo queries (`ST_DWithin` along a route), vector search for RAG, Greek
full-text search, transactions for the atomic swap of each ΜΥΦΑΗ snapshot,
monthly partitions for `status_events`, and exact `NUMERIC` money. The old backend
used MongoDB.

## Decision
One PostgreSQL 16 instance with `postgis`, `vector`, `pg_trgm` and `unaccent`,
enabled by the baseline migration. The image is built from `pgvector/pgvector:pg16`
plus `postgresql-16-postgis-3` from PGDG (`infra/postgres/Dockerfile`).

`postgis/postgis:16-3.5` was tried first: it is based on Debian bullseye, which
PGDG no longer serves, so adding pgvector to it failed with apt 404s.

## Consequences
- One backup, one connection pool, joins across geo, vectors and business tables.
- We own the image build; rebuilds pick up PGDG point releases.
- The `ilektron-mongo` container of the old backend is left untouched.
