# Φ4β-T3 evidence: the forecast badge in the live slip (24/12/2026)

M19's badge in the planner's slip, built in React from the mockup approved in T2
(`design/mockup-weather/`), with the owner's answers to its open decisions on 24/12/2026:

- the band limits, ≤ 5 °C cold and ≥ 35 °C hot, are approved, and the band is that of the whole
  degree shown (halves away from zero);
- the heat gets its own "slower" statement and slip line, in the words proposed;
- the copy table is approved as it is, «Πρόγνωση στον σταθμό 1» included;
- under 860 px the stub, badge included, stays above the list of options.

Kept as the mockup's README proposed: beyond the 9-day horizon the badge is the dashed box with
one more line; the "sample" label comes with the offline mode; the handover point's page
(`/handover/:point`, copy `weather.label.point`) comes in Φ5.

## What changed

| Where | What |
|---|---|
| `config/weather.yaml` | `limits_status: approved` |
| `services/api/ilektron_api/domain/weather/advice.py` | `shown_degrees` (Decimal, `ROUND_HALF_UP`) and `band_of` on it; the heat's advice is `hot.cabin`, `hot.slower` |
| `services/api/ilektron_api/weather/schemas.py`, `apps/web/src/lib/api/{openapi.json,schema.d.ts}` | `band`'s description: the band of the degree as shown |
| `docs/adr/0029-weather-at-the-charge.md` | status approved, the banding, the advice keys, a section on the badge |
| `apps/web/src/components/Slip/SlipWeather.tsx`, `.module.css` | the badge: mild, the cold or hot panel, unavailable or beyond the horizon, nothing without an answer |
| `apps/web/src/lib/weather.ts` | `formatDegrees` (U+2212, U+202F, halves away from zero, never «−0 °C») and `forecastTime` (Europe/Athens: the clock on the plan's day, weekday and date on another) |
| `apps/web/src/components/Slip/Slip.tsx` | the badge between the facts and the note |
| `apps/web/src/i18n/{el,en}.json`, `copy.test.ts` | `weather.*`, checked against the mockup |
| `apps/web/src/test/api.ts`, `design/tools/fixture.cjs` | the fixtures' limits read approved |
| `design/tools/weather-states.cjs`, `shot-slip-weather.cjs`, `audit-slip-weather.cjs` | the four states, the shots, the audit |
| `design/mockup-weather/README.md` | the answers to the eight decisions; the page itself is unchanged |
| `README.md`, `docs/adr/README.md`, `docs/screenshots/` | the limits approved, the badge described, the test counts; the README's shots taken again at 22:07, six of them with the badge or the newer ΜΥΦΑΗ stamp (the other twelve came out byte for byte the same) |

## 1. The approvals in the API (test first)

`pytest-red.txt`: the new and changed tests against the old code, 6 failed and 14 passed
(`--tb=short`). `pytest-green.txt`: 20 passed after the change. They check that 34.5 °C is hot
and 5.4 °C cold (shown as 35 and 5), 5.5 °C and 34.4 °C mild, −2.5 °C banded as −3 (away from
zero, not to the even −2), that the answer keeps MET's 5.4 while it bands 5, that the heat
carries `weather.advice.hot.slower` after `hot.cabin`, and that the repo's file holds 5 and 35,
approved, with MET's licence URL.

## 2. The badge

- **Words.** `copy.test.ts` reads the mockup's `T` table from `design/mockup-weather/weather.js`
  and checks `weather.*` in both locales against it word for word, so the two cannot drift.
  `weather.slipTimes` became `weather.slipTimes.cold`, since the heat has its own line now.
  Three approved texts are not in the mockup, and the test holds them as approved:
  `weather.advice.hot.slower` «Με υψηλή θερμοκρασία η φόρτιση μπορεί να αργήσει.» / "In the
  heat, charging may take longer."; `weather.slipTimes.hot` «Οι χρόνοι φόρτισης στο φύλλο δεν
  λαμβάνουν υπόψη τη ζέστη.» / "The charging times on this slip don’t account for the heat.";
  `weather.beyondHorizon` «Η πρόγνωση φτάνει ως 9 ημέρες μπροστά.» / "Forecasts reach 9 days
  ahead.". One more test allows no other key, so `weather.label.point` (Φ5) and
  `weather.sample` (offline mode) wait for their steps. To see that the tests can fail, one
  word was changed, the 9 made a 10 and a key added: 3 tests failed, and passed again once the
  files were restored.
- **Format.** Whole degrees, a real minus (U+2212) and a narrow no-break space (U+202F) before
  °C; times in Europe/Athens.
- **Credit.** «Δεδομένα καιρού: MET Norway» / "Weather data: MET Norway" next to every value,
  the name linking to `source.license_url` (https://api.met.no/doc/License) in a new tab. No
  MET or Yr logo.
- **Place.** In the stub, under the facts' dashed rule and above the note. Under 860 px the
  stub, badge included, sits above the list.
- **When it is not there.** Not while the plan is being computed, and not when the plan has no
  options: there is no station 1 then, and the API's forecast is for the origin at the time of
  asking, which the heading «Πρόγνωση στον σταθμό 1» would misname (ADR 0029). Taking the guard
  out makes the Home test with no charger in range fail.

## 3a. Shots, compared with the mockup

`node design/tools/shot-slip-weather.cjs docs/evidence/phi4b-weather-t3`, at 19:43 UTC
(`shots-run.txt`), on the running stack behind Caddy (:8740: the Vite dev server and the API on
this working tree). For each state it answers `POST /v1/handover/plan` with a plan from
`design/tools/weather-states.cjs`; `live` leaves the request alone.

| State | Data |
|---|---|
| mild | plan-1, the real answer of 24/12 17:53 UTC from Athens Airport for the Model Y (`docs/evidence/phi4b-weather/plan-1.json`): 11.0 °C at station 1 for 18:00 UTC, from MET Norway |
| cold | a real MET forecast, station 1's cell on 29/12 06:00 UTC, 1.9 °C (`docs/evidence/phi4b-weather-t2/met-steps-37.93-23.93.json`), put into the same plan. The API forecasts the arrival, so no plan asked today carries it: a rendered state, as in the mockup |
| hot | a **test value**, 41.0 °C, as in the mockup; no December forecast is that hot |
| unavailable | MET not answering |
| live | the real API and MET at the time of the shot: AIA HUB first, 11 °C at 22:00, issued at 19:14 (Athens time) |

| File | What |
|---|---|
| `slip-<state>-<lang>-<width>.png` | 20 clips of the slip: 5 states × el, en × 1440, 390 |
| `badge-<state>-<lang>-<width>.png` | 16 pairs, the mockup's badge on the left (`design/mockup-weather/?state=…&lang=…`) and the live one on the right, element shots from the same browser at the same width |
| `shots.jsonl` | for each shot: the badge's text and box, the computed style of 14 of its parts in both, page overflow, overflow inside the badge, console messages |

All 20 shots are clean: no page overflow, nothing spills inside the badge, no console errors.

- **mild, cold, unavailable:** the live badge's text equals the mockup's, and its box matches
  to the pixel at both widths (cold, Greek: 246×467 at 1440 and 314×428 at 390). The one
  computed difference, in every part, is the font-family: the app names its bundled variable
  Geologica (`@fontsource-variable/geologica`) first, the same typeface the mockup uses.
- **hot:** the mockup's text plus the approved heat paragraph in the panel (the statement and
  the slip line), which the mockup did not have. So the box is taller: in Greek 246×362 against
  246×254 at 1440 and 314×342 against 314×254 at 390; in English 246×342 against 246×254 and
  314×303 against 314×234. The rest is as in the mockup.
- **Against the T2 PNGs** (`docs/evidence/phi4b-weather-t2/weather-*.png`): the mockup's page
  has not changed since fafdfa2 (its README now records the answers), and T2's own tool
  reproduces 15 of its 16 PNGs pixel for pixel; the 16th, hot el 1440, differs in glyph
  antialiasing only (`mockup-reshoot.txt`). The pairs above come from the full Chromium build
  1255, which the map's WebGL needs (through SwiftShader); T2 shot with Playwright's default
  headless shell. Between the two builds a few lines of the cold and hot panels break a word
  earlier or later (cold: «…στο φύλλο δεν / λαμβάνουν» in T2, «…στο φύλλο / δεν λαμβάνουν»
  here). Shot in the same browser, mockup and live break the same.

## 3b. Audit: axe and Tab

`AXE=<axe-core 4.14.0>/axe.min.js node design/tools/audit-slip-weather.cjs
docs/evidence/phi4b-weather-t3/audit.json`, at 19:52 UTC (`audit-run.txt`), with the WCAG 2.0
and 2.1 A and AA rules and 2.2 AA, on the same 5 states × el, en × 1440, 390: `audit.log`,
`audit.json`.

- **0 violations on all 20 pages**, inside the badge and out of it; 39 or 40 rules pass.
- **What axe left undecided:** only `color-contrast`, only at 1440, only for the badge's texts,
  and always for the reason `pseudoContent`: the ticket's punched holes (`.slip::before` and
  `::after`) keep axe from finding the background. The tool measures those texts itself, each
  colour blended over the first opaque background under it, and checks that no hole overlaps
  them. All pass: lowest 8.1:1 (the label on yellow, mild and unavailable); on the black panel
  13.08:1 for the label and 21:1 for the degrees and the time; the credit 9.18:1 and the link
  14.27:1 on yellow. At 390 the holes are hidden and axe decides the same colours itself
  (13.07, 9.15 and 14.27:1).
- **Tab**, from the top of the page into the slip and out of it: with a forecast the slip has
  11 stops and the badge's MET Norway link is the first, on screen, with its 3 px black outline
  at 14.27:1 on the yellow stub (2.4.13 asks 3:1). Unavailable has no link and 10 stops. No stop
  is hidden. At 1440 the map's canvas has its top edge under the sticky header on some pages:
  `docs/evidence/t9` found this (item 5) and it passes 2.4.11, since the rest of the canvas and
  its ring stay on screen. The tool lists it as `covered` and fails only a stop that is hidden
  at five points of its visible part.
- **Size:** the link is 76×15 inside running text, which 2.5.8 exempts from 24×24.
- **Motion:** no animation in the badge.
- **Headings:** H2 «Φύλλο φόρτισης», then H3 «Πρόγνωση στον σταθμό 1».
- **What a screen reader reads** (`aria` in `audit.json`), cold in Greek: the region
  «Πρόγνωση στον σταθμό 1», the image «Κρύο», the heading, «2 °C Τρί 29/12, 08:00», the
  sentence on the slower charge and the slip's times, a list of the two actions, then the issue
  time and the link MET Norway.

## 4. Tests and checks

| Suite | Before | Now | New |
|---|---|---|---|
| Python unit | 529 | 534 | +5, as in step 1 (`test-unit.txt`) |
| Python integration | 342 | 342 | 2 changed: the plan's answer reads approved, the fit's hot stop carries `hot.slower` (`test-integration.txt`) |
| Web | 276 | 304 | +28: `lib/weather.test.ts` 10; `SlipWeather.test.tsx` 8 (mild, cold, hot, unavailable, beyond the horizon, the issue time dated on another day, nothing without an answer, English under /en); `Home.test.tsx` 3 (the badge in its place, unavailable, none while computing or with no options); `copy.test.ts` 7 (`test-web.txt`) |

`lint.txt`: `make lint` passes (API types up to date, ruff, ruff format, mypy, tsc).
`mypy-strict.txt`: `mypy --strict` on `advice.py` and `schemas.py`, no issues.

## Data

No value is presented as real unless it is: mild and live are MET's own answers through the
API; cold is a real MET value from another hour, put into the plan and named a rendered state
in the tool; hot is a test value, named so. MET Norway is credited next to every value, with a
link to its licence, and no logo is used.
