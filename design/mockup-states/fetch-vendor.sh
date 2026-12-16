#!/usr/bin/env bash
# Fetches the map libraries the states mockup imports into design/vendor/ (git-ignored).
set -euo pipefail
cd "$(dirname "$0")/.." && mkdir -p vendor && cd vendor
for f in maplibre-gl.mjs maplibre-gl-shared.mjs maplibre-gl-worker.mjs maplibre-gl.css; do
  curl -fsS -o "$f" "https://cdn.jsdelivr.net/npm/maplibre-gl@6.22.0/dist/$f"
done
curl -fsS -o basemaps.mjs https://cdn.jsdelivr.net/npm/@protomaps/basemaps@5.7.2/dist/esm/index.js
ls -l
