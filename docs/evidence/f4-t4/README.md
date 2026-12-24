# Φ4-T4: the handover plan (POST /v1/handover/plan) and the live slip (ADR 0027)

`POST /v1/handover/plan` is the ranking of ADR 0026, run from a handover point or from the
driver's position:
- it weighs time as `config/ranking.yaml` does and offers public chargers only;
- it adds `range_added_km`, how far the charge takes the car, rounded down;
- a car without a DC port or without DC figures gets AC options only, with `plans.dc` saying
  why (ADR 0024): no power is assumed.

Every option of the rank and of the plan now carries its station's week (`hours`). The home
page's planner calls the plan, so the slip shows live options where it used to end in its error
state. The slip's copy, the hours tag and the removal of the «Μόνο για πελάτες» tag were approved
by Κωνσταντίνος on 24/12/2026.

Run on 24/12/2026 against the dev stack:
- `make dev`: the API with `--reload`, Vite with HMR;
- OSRM v26.6.1 up with `make routing`;
- the dev database with 4,345 visible locations.

The live checks go through Caddy (`:8740/api`), as the web does. The browser shots are Chromium
under Playwright, on `:8740`.

## The files
**Live, through Caddy (`live.txt`)**

`live.sh` writes `live.txt` and the four JSON bodies next to it. Section 8 stops OSRM and
starts it again. Its sections:

1. **Model Y from ath-airport, 20 → 80 %, the planner's defaults.** Body:
   `plan-modely-ath-airport.json`.
   - 200 in 0.078 s, 203 stations considered.
   - Excluded: 2 incompatible, 8 out of service, 1 restricted, 19 closed.
   - `energy_kwh` 45.0 and `range_added_km` 269; `plans` names no gap for AC or DC.
   - #1 is AIA HUB: CCS 300 kW, a 7 min drive (3,242 m), 16 min at 197.9 kW, 50.0 kWh
     billed, 26.50–27.50 €, C 35.17. All six options are open round the clock.
   - Explanation: «Ο σταθμός «AIA HUB» κοστίζει 1,12 € λιγότερο και γλιτώνει 12 λεπτά.»
2. **The same plan, five times.** 0.069 to 0.074 s each.
3. **Model Y from piraeus-port, whose stations carry weekly hours.** Body:
   `plan-modely-piraeus-port.json`.
   - 200 in 0.163 s, 526 considered, 71 of them closed now.
   - #1 is PPA Hub, C 34.17.
   - #3, BP Kalypso R114, is open 06:00–21:59 every day. #6, Chargespot JYSK Peiraia, is open
     Mon–Fri 09:00–21:00 and Sat 09:00–20:00.
   - Explanation: «Ο σταθμός «PPA Hub» κοστίζει το ίδιο και γλιτώνει 4 λεπτά.»
4. **From coordinates, as from the driver's position: Syntagma (OSM node 5374534510).** Body:
   `plan-modely-syntagma-latlon.json`.
   - 200 in 0.23 s; `origin.point` is null.
   - 791 considered, 105 of them closed now.
   - #1 is Village Rentis HUB, C 36.83.
5. **Mercedes B 250 e from her-airport, 10 → 90 %.** The car has no DC port (ADR 0024). Body:
   `plan-b250e-her-airport.json`.
   - `plans.dc` is `no_port`, and all six options are AC.
   - 91 considered; `range_added_km` 119.
   - #1 is METRO Cash & Carry: T2 22 kW, 132 min at the car's 11 kW, 24.086 kWh billed,
     11.13 €, C 55.80.
   - Explanation: «… κοστίζει 0,10 € λιγότερο, στον ίδιο χρόνο.»
   - No vehicle in the catalogue has a DC port without a DC curve, so the `no_curve` plan is
     shown by its test only.
6. **Errors.** Every problem's `instance` is `/api/v1/handover/plan`.
   - An unknown vehicle is 404 `vehicle_not_found`.
   - An unknown point («atlantis») is 404 `point_not_found`.
   - «ATH Airport» is 422 `string_pattern_mismatch`.
   - A point with coordinates is 422 «a point or coordinates, not both».
   - lat without lon is 422 «a point, or both lat and lon».
   - lat and lon swapped is 422: lat must be at least 34, and lon at most 30.
   - `soc_to` below `soc_from` is 422.
   - `weights` is 422 `extra_forbidden`. The plan takes the configured weights; the rank takes
     others.
7. **The plan is the rank from the point.** `POST /v1/stations/rank` from ath-airport's
   coordinates gives the same six stations and connectors, in the same order.
8. **OSRM stopped, then started again.**
   - With OSRM stopped, the plan is 503 `routing_unavailable` in 0.030 s.
   - The API logs «ranking without roads: 1 of 2 tables failed, 1 cancelled: no answer
     (ConnectError)».
   - Once OSRM is healthy, the plan is 200 again, in 0.088 s.

**The registry's weeks (`hours.txt`)**

`hours.sh` reads `opening_times` for every visible location of the dev database. It reads each
week with the API's `weekly_hours`, then writes the tag with the web's `weekGroups`.
- 18 locations have no hours: no week, or a period that cannot be read.
- 3,699 are always open («Ανοιχτό 24/7»).
- 628 have regular periods. 217 of them keep the same hours every day, so their tag names no
  days.
- The commonest tag is «Ωράριο Δευ–Παρ 08:00–21:00 · Σάβ 08:00–20:00», 168 times.
- Tag length: median 26 characters, p90 44, p99 80, longest 124 (GR-PPC-Scs42726-L).
- The longest piece the slip keeps on one line is 21 characters.
- 7 weeks have a day with two periods or more. No period runs past midnight.

**The slip (`slip/`)**

`design/tools/shot-slip.cjs` shoots the slip (`#plan`) on the home page in seven states:

| State | What it is |
|---|---|
| `live` | live data: the plan made on load, as §1 |
| `hours` | live data: the plan from piraeus-port, as §3 |
| `routing` | the plan answered 503 `routing_unavailable` by the script |
| `server` | the plan answered 500 by the script |
| `empty` | the live plan with its options removed |
| `emptyYou` | the same from the device's position (Syntagma) |
| `hard` | the live plan, with rows 1 and 2 given the registry's two hardest weeks |

The `hard` weeks are GR-PPC-Scs42726-L's and GR-HEC-SE003's. They test the layout only and are
not the hours of the stations they are drawn on.

`hours` and `hard` were shot at 1440, 390, 360 and 320 px, the rest at 1440 and 390, each in
Greek and English: 36 shots. `shots.jsonl` holds all 36 records: the status line, the note, the
rows, each hours tag's lines as drawn, overflow and the console. 20 of the PNGs are kept.
- No shot overflows.
- **live:** «Οι πιο συμφέρουσες στάσεις κοντά στο σημείο», 6 rows. The note: «Ελέγξαμε 203
  σταθμούς σε ακτίνα 15 χλμ. Η σειρά βγαίνει από το κόστος της φόρτισης και τον χρόνο ως το
  τέλος της, με κάθε ώρα να μετράει 20 €. Όσοι δεν φαίνονται ελεύθεροι τώρα ή δεν δηλώνουν τιμή
  έρχονται μετά.»
- **hours:** rows 3 and 6 carry «Ωράριο 06:00–21:59» and «Ωράριο Δευ–Παρ 09:00–21:00 · Σάβ
  09:00–20:00»; the note counts 526.
- **routing:** «Το πλάνο δεν υπολογίστηκε. Η υπηρεσία δρομολόγησης δεν απαντά αυτή τη στιγμή,
  οπότε δεν μετρήθηκαν οι διαδρομές ως τους σταθμούς. Ξαναδοκιμάστε σε λίγο.» The console has
  three 503s, since the global retry policy tries twice more.
- **server:** «Το πλάνο δεν υπολογίστηκε. Ο διακομιστής απάντησε με σφάλμα. Ξαναδοκιμάστε σε
  λίγο.», after three 500s.
- **empty:** «Σε 15 χλμ. από το σημείο δεν βρέθηκε φορτιστής που να εξυπηρετεί αυτό το μοντέλο
  τώρα.» **emptyYou** says «από εσάς», and its note counts 791.
- **Where the hours tags break.** The 16 shots of `hours` and `hard` draw 32 tags. All stay
  inside their row, and every line ends after «·», after a comma, or is «Ωράριο» («Hours»)
  alone.
  - `hours`: 1 and 2 lines at 1440 and 390. At 360, 3 in Greek, where «Ωράριο» stands alone,
    and 2 in English. At 320, 3 in both.
  - `hard`: 5 and 4 lines at 1440, 8 and 6 at 320.

**The page (`home/`)**

`design/tools/shot-home.cjs` shot the whole page at 1440 and 390 px: live in Greek
(`live-*`), live in English (`live-en-*`), and with the fixture (`fx-*`). All six reports are
kept. Of the images, only three folds (the first screen: the hero, the planner and the photo)
and the fixture's slip are kept; the full pages and the other sections' crops are not.
- In every report the map is drawn, nothing overflows, and nothing was held or failed.
- Each log has the six `net::ERR_ABORTED` requests of StrictMode's first mount in dev, then a
  200 for each, and one 200 for `/api/v1/handover/plan`.
  - In two runs (`live-390`, `live-en-1440`), `/handover/points` is logged twice as 200.
  - The cancelled request had already had its answer's headers, so Playwright logged its
    `response` before `requestfailed`.

**Against the reference.**
- `fx-1440-slip.png` is the slip drawn from the fixture. `design/tools/fixture.cjs` now answers
  the plan with the reference slip as a `HandoverPlanOut`:
  - names, distances, kW and minutes read off the image, and coordinates off its map, not
    surveyed;
  - the point's configured coordinates;
  - the API's own losses and road data.
- `ref-1440-slip.png` is the same area cut from `design/reference-desktop-full.png`.

Compared by eye:
- The rows match: names, logos, «Σπάτα, 170 μ.», tags and minutes 16, 18, 16, 16, 19, 16.
- The heading is the approved «Οι πιο συμφέρουσες στάσεις…»; the reference has «Οι πιο
  γρήγορες…».
- The note is the approved one. The reference's reads «…από τα λεπτά φόρτισης και την απόσταση
  ως τον σταθμό.»
- The page's map is MapLibre on the project's basemap, with «© OpenStreetMap» and the point's
  yellow diamond, fitted to the stations. The reference's is Leaflet on Stadia tiles, over a
  wider area.
- The two images differ in size (1320×936 and 1360×950), so no pixel diff was made.

**Accessibility (`live-1440-*`, `live-390-*`)**

`design/tools/audit.cjs` with axe-core 4.14.1, on the live page:
- axe finds 0 violations at either width, and 39 rules pass.
- The Tab walk has 70 stops at 1440 and 64 at 390, with no problems.
- Targets under 24 px: 12 at 1440 and 10 at 390, all of them the fleet table's model buttons,
  which are spaced. Under 44 px: 44 and 38.
- 11 headings, 13 landmarks, no image without alt, nothing running and no console errors.
- `*-aria.yml` is the accessibility tree.

**The contrast axe left undecided (`live-*-contrast.json`)**

`design/tools/contrast-undecided.cjs` opens the audited page again and measures each node of
axe's undecided `color-contrast`.

At 1440, 62 nodes are undecided.
- **59 are blamed on `.slip`'s pseudo-elements**, the two 26 px notches.
  - axe 4.14's `findPseudoElement` gives up on any node under an element whose `::before` and
    `::after` cover more than a quarter of the node.
  - None of the 59 lies under a notch, and none sits on a see-through background.
  - All 59 pass their level. The lowest is «λεπτά», #55585c on #fff: 7.15:1, where 4.5:1 is
    needed.

| Text | Background | Ratio | Nodes |
|---|---|---|---|
| #423600 | #ffd000, the stub | 8.09:1 | 5 |
| #000 | #ffd000, the stub | 14.27:1 | 2 |
| #000 | #fff, the slip | 21:1 | 31 |
| #000 | #ffd000, a tag | 14.27:1 | 1 |
| #fff | #000, a tag | 21:1 | 6 |
| #55585c | #fff, the slip | 7.15:1 | 7 |
| #fff | #000, a map pin | 21:1 | 6 |
| #000 | #fcfdfd, the map | 20.57:1 | 1 |

- **The other 3.**
  - The wordmark's «i», in the header and in the footer: its glyph is not painted
    (`-webkit-text-fill-color: transparent`). The «ı» seen is drawn by `::after`, #000 on #fff.
  - The point's `<select>`, whose background image is its arrow: #000 on #fff, 21:1.

At 390, 6 nodes are undecided, none of them from the notches, which are hidden at 860 px and
below:
- the two «i»;
- the select, 21:1;
- the hero's line, which partly overlaps the yellow panel: #000 on #ffd000, 14.27:1;
- map pin 6, `aria-hidden` and «too short»: #fff on #000, 21:1;
- the OSM credit link, which «contains an image»: #000 on #fcfdfd, 20.57:1.

**Suites**
- `test.txt`: `make test`.
  - Python: 468 passed (317 integration deselected).
  - Web: 276 passed in 22 files.
- `test-int.txt`: `make test-int`, 317 passed.
- `lint.txt`: `make lint`.
  - The API types check passes, against `openapi.json` regenerated by `make api-types`.
  - ruff check and format pass.
  - mypy finds no issues in 29 files. mypy `--strict` was also run by hand on the 7 API
    modules this task adds or changes, with no issues.
  - tsc passes.

After T3, Python went from 453 to 468 tests, integration from 290 to 317, and the web from 250 in
21 files to 276 in 22. The pytest runs used `PYTEST_ADDOPTS=--tb=short`.

## Tests that were seen to fail first
- **The weeks (API).** `tests/domain/test_ranking_hours.py` failed at import (`cannot import
  name 'Period'`) before `domain/ranking/hours.py` existed. Its 27 tests pass now.
- **The plan, and the hours on the rank.** Before the code, 29 of the 69 tests in
  `test_rank_integration.py` and `test_ratelimit_integration.py` failed:
  - the hours: `test_an_option_says_where_on_what_when_and_for_how_much` and
    `test_a_station_carries_its_week_when_the_registry_gives_one`;
  - the plan:
    - from a point;
    - from coordinates;
    - never rounding up;
    - without DC figures;
    - leaving out chargers for customers only;
    - an unknown point;
    - an unknown vehicle;
    - behind the proxy;
  - 18 cases of `test_a_plan_request_outside_the_contract_is_a_422_problem`;
  - the rate-limit policy test, until the plan had its `compute` entry.
- The query-count test failed until the plan had its probes.
- **`hours.test.ts`.**
  - It failed first to resolve `./hours`, then with 8 tests failing on «weekGroups is not a
    function».
  - «names no days when every day keeps the same hours» failed until the approved rule.
- **`plan.test.ts`.** 6 failed before the code: `directionsUrl`, and `planFailure` five times.
- **`copy.test.ts`.**
  - The 8 approved-copy tests failed against T3's `el.json` and `en.json` (8 failed, 19
    passed).
  - The guard failed while «customers» was missing from `PLAN_COPY`.
- **`Home.test.tsx` against T3's page.** For this run, T3's versions of these files were put
  back: the slip, its map and styles, the page, the i18n files, `format.ts`, `plan.ts` and the
  API types. The new tests were kept.
  - 12 of the 15 failed. T3's `<OptionRow>` throws on the new answer, so the «Φύλλο φόρτισης»
    region is gone. A 500 read «Δεν φτάσαμε στον διακομιστή…» rather than the server error.
  - These 3 pass on the old page too:
    - the busy state, with the button held;
    - the one wider search when nothing is in range;
    - the message when the server cannot be reached.
  - The files were restored, checked with `md5sum -c`.

## Mutations
Each change was made by hand and the tests run. The file was then restored, checked with `cmp`
and `md5sum -c`.

| Mutation | Result |
|---|---|
| Plan: the range rounded half up | caught, 1 failed / 27 passed (never rounding up) |
| Plan: `public_only=False` | caught, 1 failed / 27 passed (customers only left out) |
| Plan: `origin.point` always null | caught, 1 failed / 27 passed (from a point) |
| Rank: `hours` always null | caught, 2 failed / 61 passed |
| Weeks: a week of periods never read as always open | caught, 3 failed / 24 passed |
| Web: the days named even when all seven match | caught, 2 failed / 22 passed (hours.test, Home) |
| Web: days with the same hours not joined | caught, 5 failed / 19 passed (4 hours.test, Home) |
| Web: every failure read as a server error | caught, 2 failed / 33 passed (plan.test, Home) |

## What this does not show
- **The explanation on the slip.** The API sends it and the slip does not show it. Its templates,
  other than the brief's sentence, are still pending approval (ADR 0026), and the mockup has no
  place for it.
- **`plans` on the slip.** A car without DC gets AC options only, and the slip does not say why.
  The note under the vehicle field says it (ADR 0024).
- **A price on the row.** The answer carries it, but the mockup's row has no place for it, so it
  needs a mockup first.
- **`no_curve` live.** No vehicle in the catalogue has a DC port without a DC curve.
- **Phones.** The shots are Chromium at set widths, not real devices.
- **Known limits, left for later:**
  - «20 → 80%» breaks after the arrow at 360 and 320 px.
  - The point's diamond sits over map pins: it covers pin 6 at 390 px, partly covers pin 6
    in the live slip at 1440, and partly covers pins 1 and 2 in the fixture slip at 1440.
  - The empty state keeps the whole note, so it says how the rows are ordered when there are
    none.
  - The note says nothing of the detour term; it would go stale if `detour_eur_km` were set.
  - City names are printed as the registry gives them, in mixed case and script.
  - Times such as «21:59» are shown as the registry gives them.

## To run it again

```sh
bash docs/evidence/f4-t4/live.sh     # §8 stops OSRM and starts it again
bash docs/evidence/f4-t4/hours.sh
DISPLAY=:0 node design/tools/shot-slip.cjs docs/evidence/f4-t4/slip > docs/evidence/f4-t4/slip/shots.jsonl
# shot-home also writes the full page and every section's crop; only the files listed above were kept
H=docs/evidence/f4-t4/home
for w in 1440 390; do
  DISPLAY=:0 node design/tools/shot-home.cjs $w $H/live-$w > $H/live-$w-report.json
  DISPLAY=:0 node design/tools/shot-home.cjs $w $H/live-en-$w --path=/en > $H/live-en-$w-report.json
  DISPLAY=:0 node design/tools/shot-home.cjs $w $H/fx-$w --fixture > $H/fx-$w-report.json
done
python3 -c "from PIL import Image; Image.open('design/reference-desktop-full.png').convert('RGB').crop((40, 900, 1400, 1850)).save('$H/ref-1440-slip.png')"
for w in 1440 390; do
  AXE=…/axe.min.js DISPLAY=:0 node design/tools/audit.cjs $w docs/evidence/f4-t4/live-$w
  DISPLAY=:0 node design/tools/contrast-undecided.cjs docs/evidence/f4-t4/live-$w-audit.json > docs/evidence/f4-t4/live-$w-contrast.json
done
```
