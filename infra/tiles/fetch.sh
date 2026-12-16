#!/usr/bin/env bash
# Extracts the Greece basemap from a Protomaps daily build into data/tiles (ADR 0003).
# Needs the pmtiles CLI, v1.31 or later: https://github.com/protomaps/go-pmtiles/releases
# Usage: infra/tiles/fetch.sh [YYYYMMDD]   (default: the newest build)
# The region is greece-region.geojson next to this script (see make_region.py).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DATA="$ROOT/data/tiles"
REGION="$ROOT/infra/tiles/greece-region.geojson"
MAXZOOM="${TILES_MAXZOOM:-15}"

if ! command -v pmtiles >/dev/null; then
  echo "pmtiles CLI not found; see https://github.com/protomaps/go-pmtiles/releases" >&2
  exit 1
fi

BUILD="${1:-$(curl -fsS https://build-metadata.protomaps.dev/builds.json \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)[-1]["key"].removesuffix(".pmtiles"))')}"
OUT="greece-$BUILD.pmtiles"

mkdir -p "$DATA"
if [[ ! -f "$DATA/$OUT" ]]; then
  pmtiles extract "https://build.protomaps.com/$BUILD.pmtiles" "$DATA/partial-$OUT" \
    --region="$REGION" --maxzoom="$MAXZOOM"
  mv "$DATA/partial-$OUT" "$DATA/$OUT"
fi
pmtiles verify "$DATA/$OUT"
# The web app always asks for greece.pmtiles; a refresh only moves the link.
ln -sfn "$OUT" "$DATA/greece.pmtiles"
du -h "$DATA/$OUT"
