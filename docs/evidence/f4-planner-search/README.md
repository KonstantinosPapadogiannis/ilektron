# The planner's vehicle search over the whole catalogue

Task C, from `design/mockup-planner-search/` (approved 24/12/2026, with Task B's logos), on the real
page. The planner's vehicle field is no longer a `<select>` of the fleet's 23 models. It is an
ARIA 1.2 editable combobox over the 901 vehicles of the catalogue
(`apps/web/src/components/Planner/VehicleSearch.tsx`). The decisions are in ADR 0024.

- Down or Alt+Down opens the 23 checked models. Typing searches the API
  (`GET /v1/vehicles?query=…&limit=21`) 180 ms after the last key. The list shows the checked models
  that match, then up to 20 catalogue rows.
- The makers' spellings are found too: «Mercedes-Benz EQA», «Škoda», «MINI» (migration 0007, commit
  ef6f8f0).
- The logos are the fleet table's (`CarLogo`), at 0.72 of their size. The active row multiplies the
  white of a file such as Porsche's into its yellow.
- A car without fast charging says «μόνο AC» in place of «N kW DC». Chosen, the note under the field
  adds «Δεν έχει γρήγορη φόρτιση (DC): φορτίζει μόνο σε φορτιστές AC.» (copy approved 24/12/2026).
- The planner plans with any vehicle of the catalogue, given whole or by its id (`PlannerHandle.plan`).

The check ran on 24/12/2026 against the dev stack behind Caddy (:8740): Vite with HMR, and the API
on the dev database (901 vehicles, migration 0007).

## The files

- `search/`: `design/tools/shot-planner-search-live.cjs`, in a visible browser (`DISPLAY=:0`), at
  1440 and 390, in Greek and English. That makes 15 states each, 60 shots, plus `<w>-report.json`.
  - The script drives the real component through the states of `design/tools/shot-planner-search.cjs`,
    with the same keys and queries, against the live API.
  - Only `/handover/points` is answered from `fixture.cjs`, because that endpoint comes with Φ4-T2.
  - The mockup's `audi-1c` (question 7, answered «no») is replaced by two states. `nodc` types «zoe»
    and presses Down. `nodc-chosen` then presses Enter.
  - **0 axe violations in all 60.** That is axe-core 4.14.1, with WCAG 2.0/2.1 A and AA and 2.2 AA, run
    on the planner form. 18 to 22 rules pass in each state. axe could not decide colour contrast on 1
    to 4 nodes per state: the point `<select>`, the battery fields and their labels, and rows under the
    list's edge.
  - **The states, per `1440-report.json`.** The other three reports match it, apart from the language.

    | State | Rows | What it shows |
    |---|---|---|
    | closed | – | Tesla Model Y Long Range AWD Launch Series. |
    | browse | 23 | «Ελεγμένα από εμάς», status «23 μοντέλα.» |
    | kona | 10 | Both groups. |
    | audi, audi-end | 21 | Status «21 μοντέλα. Βλέπετε τα πρώτα 20. …» |
    | nologo | 1 | «sono»: Sono's name beside an empty slot. |
    | opel | 20 | |
    | vinfast | 4 | |
    | multiply | 20 | «porsche». |
    | none | 0 | «Κανένα μοντέλο για «ioniq 9».», with its explanation. |
    | loading | 0 | `aria-busy`, «Ψάχνουμε…». |
    | error | 0 | «Η αναζήτηση δεν ολοκληρώθηκε.», keeps the Tesla, «Ξαναδοκιμάστε». |
    | chosen | – | Hyundai Kona Electric 39 kWh. |
    | nodc | 11 | «zoe»: 8 «μόνο AC», 3 «46 kW DC». |
    | nodc-chosen | – | Renault Zoe Q210, with the unchecked and no-DC notes. |

  - **Keys**, the same at both widths and in both languages:
    - Tab enters the field and selects its text. The next Tab goes to the battery field.
    - Escape keeps «Tesla Model Y Long Range AWD Launch Series».
    - Enter on «kona 39» picks Kona Electric 39 kWh (2020).
    - In the error state, Tab reaches «Ξαναδοκιμάστε» and the list stays open. The button refetches,
      and the focus returns to the field.
    - In `nodc`, Down then Enter picks Renault Zoe Q210, 22 kWh, «μόνο AC».
  - **Requests**: each search sent exactly one request, 11 for 11 searches, all with `limit=21`.
  - **Errors** on the page: the 404 of `/api/v1/handover/plan` (Φ4-T4), and the deliberate 500 for
    «ioniq 5» (the `error` state).
  - **Multiply**: in `1440-multiply.png`, the Porsche crest on the active row (`40x48+465+356`) has 0
    pure-white pixels. On the idle row below (`40x48+465+494`) it has 537.
- `compare.sh` → `compare.txt`: the same states shot headless (`HEADLESS=1`), the way the approved
  shots were taken, and compared pixel by pixel. The details are under «Against the approved shots».
- `live-1440-audit.json` and `live-390-audit.json` (with `live-*-aria.yml`): `design/tools/audit.cjs`
  on the whole page, run like Task B's.
  - **0 axe violations** at both widths. 38 rules pass, as in Task B.
  - The Tab walk has 55 stops at 1440 and 49 at 390, with no problems: each is on screen, has its
    ring and is covered by nothing.
  - Against Task B's walk, exactly one stop changed: `select#…-car` became `input#…-car-input`, still
    named «Όχημα».
  - axe leaves colour contrast undecided on 8 nodes at 1440 and 4 at 390, one fewer than Task B at
    each width. The node that went is the old `<select>`. axe decides the input, and it passes.
  - `under24` is the same as Task B's: the fleet's 12 and 10 model buttons, all spaced. There is no
    overflow, nothing is still moving, every image has `alt`, and there are no errors.
- `test.txt`: 315 Python unit tests and 250 web tests in 21 files, all passed. Before Task C there
  were 210 in 18. The new tests:
  - `lib/vehicleSearch.test.ts`: the matching rule against the API's (makers' spellings, word starts,
    «ioniq5», «e208», «eqa250», accents), and the rows' order, deduplication and «more».
  - `components/Planner/VehicleSearch.test.tsx`, 14 tests:
    - every key above and the debounce (one request);
    - the groups and their names, the row contents and the logo box;
    - «μόνο AC», none, error and retry, the skeleton and kept rows, click and focus-out;
    - Enter sending the form when the list is closed, and English.
  - `components/CarLogo/CarLogo.test.tsx`: file, box, margin, look and tint, and the `LogoTints`
    filters.
  - `Planner.test.tsx` covers planning with a model from outside the fleet: whole (Zoe, no DC) or by
    id (EQA, fetched once). An unknown id is ignored.
  - `i18n/copy.test.ts` holds every search text word for word to `combobox.js`, in el and en, and
    checks the no-DC copy.
  - `charging.test.ts`: no minutes and no curve samples without DC.
- `test-int.txt`: 214 integration tests against Postgres and Redis, all passed. Five are new in
  ef6f8f0: the makers' spellings found by the search, and `fleet.ts` compared with the migration's
  map.
- `lint.txt`: `make lint`, exit 0, and the web build, exit 0. The 1,157 kB basemap chunk warns, from
  MapLibre, as before.

## Against the approved shots

`compare.txt`. AE is the count of pixels that differ by more than 2 % (and 10 %). «where» is the box
that holds them all.

- **Greek, against Task B's shots** (`docs/evidence/f4-car-logos-all/search/`):
  - 1440: 10 of 13 states are identical, 0 pixels.
  - 390: 9 of 13 states are identical, 0 pixels.
  - browse, kona and opel differ by 508 to 2,182 pixels at each width. All of them sit inside the
    logo column (x 454–514 at 1440, 110–170 at 390).
    - Zoomed side by side, the marks are the same. Their edges are anti-aliased a fraction of a pixel
      apart (BMW, Citroën, Hyundai, Opel).
    - The page lays out the row from the live data, and the mockup laid out its copy of it.
  - `none` at 390 differs by 622 pixels at 2 % and by 0 at 10 %: anti-aliasing of the text.
- **English, against the mockup's own shots** (`design/mockup-planner-search/1440-en-*`). They were
  taken before Tasks A and B, and Task B shot no English.
  - closed, loading and error are identical.
  - The other states differ, because the data and the logos have changed since:
    - The mockup has no logos.
    - Its rows are the ones Task A fixed, such as VinFast «8 eco extended range» with 87.7 kW DC.
    - Its nologo state typed «cupra», and its none state typed «corsa».
    - In `chosen`, the note adds «Its charging curve is an estimate…», because Task A marked the
      Kona 39's curve an estimate.
  - The mockup had no `multiply` state in English.
- **The visible shots** in `search/` differ from the approved ones by about 2 to 6 % of their pixels,
  with the same size and layout. The approved shots were taken headless, with software GL and hidden
  scrollbars. A visible browser draws a classic scrollbar about 15 px wide, anti-aliases on the GPU and
  selects text in another colour.
- **The fleet section** did not change. Task B's `live.sh` was run again into a scratch folder, so its
  evidence stayed as it was. Its output was compared with Task B's:
  - `live-1440-fleet.png` and `live-390-fleet.png`: 0 pixels differ.
  - The 65-make table (§5) has the same rows, boxes, margins, looks and heights («all as recorded»).
    Its shots differ only in how a few rows are rasterised: the same content.
  - The report no longer finds the tint filters inside `#fleet`, because `LogoTints` now sits in
    the layout. The Hyundai and Škoda marks are still drawn in `#002C5F` and `#0E3A2F`.

## To run it again

```sh
AXE=…/axe.min.js DISPLAY=:0 node design/tools/shot-planner-search-live.cjs 1440 docs/evidence/f4-planner-search/search
AXE=…/axe.min.js DISPLAY=:0 node design/tools/shot-planner-search-live.cjs 390 docs/evidence/f4-planner-search/search --path=/en
AXE=…/axe.min.js bash docs/evidence/f4-planner-search/compare.sh > docs/evidence/f4-planner-search/compare.txt
AXE=…/axe.min.js node design/tools/audit.cjs 1440 docs/evidence/f4-planner-search/live-1440
```
