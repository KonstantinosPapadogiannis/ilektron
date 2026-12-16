# 0004. Self-hosted OSRM; geocoding on our own data

Status: Accepted (2026-12-16)

## Context
Ranking stations (M2) needs real drive times from one origin to many stations.
Hosted routing APIs cap free use (ORS 2,000 requests/day, GraphHopper 500
credits/day) and the public Nominatim forbids production load.

## Decision
OSRM `v26.6.1` with the MLD algorithm on the Geofabrik Greece extract, run as the
`osrm` compose service (profile `routing`, port 8714). `infra/osrm/prepare.sh`
runs extract, partition and customize. Geocoding searches only our own data
(stations, addresses, cities, handover points) with trigram and unaccent;
Photon is P1.

## Measurements (2026-12-16, this machine)
- Preparation of `greece-latest.osm.pbf`: 94 s, peak RAM 2.2 GB, 2.0 GB on disk.
- Serving: 1.15 GiB resident.
- Syntagma → Athens airport: 36.3 km, 33.1 min.

## Consequences
- No per-request cost and no data leaves the machine.
- The road data date is shown in the UI; refreshing means re-running the script.
