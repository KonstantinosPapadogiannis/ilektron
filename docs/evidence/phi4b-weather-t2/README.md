# Φ4β-T2 evidence: M19 research and mockup (24/12/2026)

No UI code in this step. Approval of the mockup, the copy and the band limits comes before T3.

## Research

`design/research/weather.md` covers ABRP, Tesla, Google Maps, Zapmap and Electroverse, visited
on 24/12/2026 with Playwright (cookies declined, no login), and ends with «What follows for us».
The screenshots and page texts of those products are kept locally in `artifacts/research-weather/`.
That folder is git-ignored: the repo is public and those pages are not ours to publish.

## Mockup

`design/mockup-weather/`. See its README for the states, the data source of each, the copy table
and the open decisions.

| File | What |
|---|---|
| `weather-<state>-<lang>-<width>.png` | 16 full-page shots: cold, hot, mild, unavailable × el, en × 1440 (dpr 1), 390 (dpr 2), from `node design/tools/shot-weather.cjs docs/evidence/phi4b-weather-t2` |
| `shots.log` | Its output: page overflow 0 and overflow inside the forecast block 0 in all 16, no console errors or failed requests |
| `audit.json`, `audit.log` | `design/tools/audit-weather.cjs` with axe-core 4.14.0 (WCAG 2.0/2.1 A, AA and 2.2 AA), the mockup bar excluded: **0 violations in all 16**. Every Tab stop inside the forecast blocks (the MET Norway link, 2 per page when a forecast exists) shows a focus outline. Controls under 24×24: none. The MET Norway link is 77×15 inside running text, so 2.5.8 exempts it |
| `plan-skg-airport.json` | A live plan from skg-airport at 18:42 UTC (one request to MET): 8.9 °C at 19:00 UTC, mild. It shows the field live on a second point, and it is why the cold state uses the airport cell's 29/12 step instead |
| `met-steps-37.93-23.93.json` | The 89 forecast steps cached in Redis for station 1's cell (`weather:met:37.93:23.93`, issued 17:14:59 UTC), read without a new request to MET. The cold state's 1.9 °C (29/12 06:00 UTC) comes from here. Minimum 1.7 °C, maximum 14.7 °C, 5 steps ≤ 5 °C, none ≥ 35 °C |

The first audit run found one violation outside the badge: the mockup's wordmark link had an
`aria-label` that didn't contain its visible text (label-content-name-mismatch). The mockup now
draws the wordmark as the live header does (a plain «i» in the text, the dotless glyph painted
over it), and the rerun is clean.

Data rules held: the mild state is the API's own answer; cold is a real MET forecast combined
with the same plan, and the mockup says so; hot is a labelled test value. MET is credited
next to every value as «Δεδομένα καιρού: MET Norway» with a link to its licence, and no logo is used.
