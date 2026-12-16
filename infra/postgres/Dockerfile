# PostgreSQL 16 + pgvector + PostGIS 3 in one image (ADR 0002).
# Base is the official pgvector image (current Debian, PGDG repo already set up);
# postgis/postgis:16-3.5 is on bullseye, which PGDG no longer serves.
FROM pgvector/pgvector:pg16

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16-postgis-3 \
 && rm -rf /var/lib/apt/lists/*
