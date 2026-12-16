# 0003. Self-hosted PMTiles basemap

Status: Proposed. Decided in Φ5 after comparing against the approved mockup.

## Context
The mockup used Stadia raster tiles. A third-party tile host sees every visitor's
IP, which needs consent before the map loads, and Stadia's free tier is
non-commercial only.

## Decision
MapLibre GL with a Greece extract of the Protomaps basemap as a PMTiles file served
by Caddy. Fallback, if the style cannot match the mockup: Stadia `alidade_smooth`
on its EU endpoints, behind a consent placeholder.

## Consequences
- No third-party request for the map, so no cookie banner for it.
- Disk size of the extract and the style licences: to be verified (plan §6, items 5 and 14).
