# Φ5-T1 evidence: research and mockups for the map, the station and the handover point (24/12/2026)

No UI code of the app in this step. The owner approves the mockup, the copy and the open decisions first.

- Research: `design/research/map-station.md` (Zapmap, Chargemap, PlugShare, Electromaps, ABRP, Octopus
  Electroverse, Google Maps). It was done from public pages through web search; the products themselves were
  not opened, and the document says so.
- Mockup: `design/mockup-map-station/`. Its README has the data of each state, the copy table and the open decisions.

| File | What |
|---|---|
| `<page>-<state>-<lang>-<width>.png` | 100 full-page shots: 22 states and 3 with something open (a chosen station, the filters, the chargers) × el, en × 1440 (dpr 1), 390 (dpr 2). Reduced to 200 colours to keep the repo small |
| `shots.log` | Page overflow 0, no clipped text, no console errors or failed requests in all 100. Letters outside our glyph files (Latin, Greek, Cyrillic) are drawn by MapLibre itself and left out of the count |
| `audit.json`, `audit.log` | axe-core over WCAG 2.0/2.1 A, AA and 2.2 AA, the mockup bar left out: **0 violations in all 88 pages**. Every Tab stop shows a focus outline and none is covered; no control under 24×24. The filters by keyboard alone, el/en × 1440/390, with the address and the list following |
| `positions.log` | `design/tools/check-positions.py`: the API's 4,345 stations against the registry's own file, the sea and the declared addresses. Furthest apart: 0.0 m |
| `map-complete.log` | `design/tools/check-map-complete.cjs`: all 4,345 once at every zoom level, pin tips within 1 px of the coordinates, groups that open to the end |

The feed is the live MYFAH one, fetched at 23:17 with the project's collector (4,384 locations). The base map
is our Greece extract of the Protomaps build of 24/12/2026. Nothing was paid for and no key was used.

Not done here: a test with a screen reader, real phones, and the official price lists of the operators.
