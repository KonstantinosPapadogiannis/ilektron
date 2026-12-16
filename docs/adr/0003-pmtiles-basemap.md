# 0003. Self-hosted PMTiles basemap

Status: Accepted for the extract, 2026-12-17. The style is still to be compared with the
approved mockup in Φ5.

## Context
The mockup used Stadia raster tiles. A third-party tile host sees every visitor's
IP, which needs consent before the map loads, and Stadia's free tier is
non-commercial only.

## Decision
MapLibre GL with a Greece extract of the Protomaps basemap as a PMTiles file served
by Caddy. Fallback, if the style cannot match the mockup: Stadia `alidade_smooth`
on its EU endpoints, behind a consent placeholder.

The extract is Greece only, cut by `infra/tiles/greece-region.geojson` (Natural Earth
10m Greece buffered by about 5 km of sea, plus Kastellorizo and the Diapontia islands,
which Natural Earth leaves out), at the build's full max zoom 15. `make tiles` runs
`infra/tiles/fetch.sh`, which writes `data/tiles/greece-<build>.pmtiles` and points
`data/tiles/greece.pmtiles` at it. `data/` and `*.pmtiles` stay out of git.

## Measured (pmtiles 1.31.2, build 20261216, basemap v4.15.2, `--dry-run`)

| Region | Max zoom | Archive |
|---|---|---|
| Greece bbox 19.2,34.7,29.7,41.8 (also takes in Turkey, Albania, North Macedonia, Bulgaria) | 15 | 993 MB |
| Greece polygon | 15 | 512 MB (chosen; 513 MB on disk, 243,134 tile entries) |
| Greece polygon | 14 (MapLibre overzooms) | 276 MB |
| Attica bbox only | 15 | 47 MB |

The chosen file passes `pmtiles verify`. OSM data as of 2026-12-16 04:00 UTC,
sha256 `9f0bae29ecb31e27150c38620f036aa71ccd670d242b1e331ae4f4d5cb0a755c`.

## Licences
- **Tiles**: an ODbL Produced Work of OpenStreetMap. Every map must show a visible
  "© OpenStreetMap" linked to https://www.openstreetmap.org/copyright. Water and earth
  polygons come from osmdata.openstreetmap.de (ODbL, covered by the same credit).
  Natural Earth parts are public domain and need no credit.
- **Landcover layer**: Daylight landcover from ESA WorldCover, CC BY 4.0. Only if the
  style draws the `landcover` layer, and then the credit must name ESA WorldCover. The
  mockup's light map does not need it, so the style leaves it out.
- **Style**: `@protomaps/basemaps` 5.7.2, code BSD-3-Clause, map design CC0.
- **Glyphs**: Noto Sans from `protomaps/basemaps-assets`, SIL OFL, with Greek. Served
  from our origin, with the OFL text alongside.
- **Sprites**: from `protomaps/basemaps-assets`, derived from MIT-licensed
  tangrams/icons (Mapzen). The MIT notice ships with them.
- **Libraries**: `maplibre-gl` 6.22.0 and `pmtiles` 4.5.0, both BSD-3-Clause. MapLibre is
  large, so the map chunk loads lazily, only when the map scrolls into view.

## Consequences
- No third-party request for the map, so no cookie banner for it. Tiles, glyphs and
  sprites all come from our origin, which the current CSP already allows
  (`connect-src 'self'`, `worker-src 'self' blob:`, `img-src 'self' data: blob:`).
- Caddy must serve `data/tiles` with HTTP range requests (its `file_server` does).
- A refresh is `infra/tiles/fetch.sh <YYYYMMDD>`, about 0.5 GB per run.
