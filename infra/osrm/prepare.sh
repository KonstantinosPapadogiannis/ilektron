#!/usr/bin/env bash
# Builds the OSRM MLD graph for Greece from data/osrm/greece-latest.osm.pbf.
# Run once after downloading the extract (and again whenever it is refreshed).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DATA="$ROOT/data/osrm"
IMAGE="${OSRM_IMAGE:-ghcr.io/project-osrm/osrm-backend:v26.6.1-amd64-alpine}"
PBF="greece-latest.osm.pbf"

if [[ ! -f "$DATA/$PBF" ]]; then
  echo "missing $DATA/$PBF; download it from https://download.geofabrik.de/europe/greece.html" >&2
  exit 1
fi
(cd "$DATA" && md5sum -c "$PBF.md5")

run() { docker run --rm -u "$(id -u):$(id -g)" -v "$DATA:/data" "$IMAGE" "$@"; }

start=$(date +%s)
run osrm-extract -p /opt/car.lua "/data/$PBF"
run osrm-partition /data/greece-latest.osrm
run osrm-customize /data/greece-latest.osrm
echo "osrm prepared in $(( $(date +%s) - start ))s"
du -sh "$DATA"
