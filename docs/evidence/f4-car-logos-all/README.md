# The makers' own logos and spellings for every make

Task B, from `design/mockup-car-logos-all/` (approved 24/12/2026; the owner's answers are at the end of
its README), on the real page. The vehicles table has 64 makes:

- 62 show their maker's own file: 37 SVG, 22 PNG and 3 WebP. No simple-icons file is left.
- Sono and e.GO Mobile show their name beside an empty slot. Sono Motors stopped the Sion in 2023,
  and sono-solar.com sells solar products. e.GO Mobile has been insolvent since 2024, and
  e-go-mobile.com is now a gambling site.
- Each make is written as its maker writes it: Škoda, Mercedes-Benz, MINI, MAXUS, OMODA, VinFast,
  VOYAH. "Opel / Vauxhall" is shown as Opel.
- SsangYong shows the KGM logo: SsangYong has been KGM since 2023.
- Tesla shows the vector T from developer.tesla.com, drawn black. tesla.com answers "Access Denied",
  and the block was not worked around.
- A wordmark that would be under 6.5 px tall gives way to the maker's emblem: Lucid, Porsche, Volvo,
  Lancia, Leapmotor and Nissan.

Each mark gets the same visual area, about 30 × 30 CSS px and at most 56 × 32, measured from its pixels
by `design/tools/logo-bounds.cjs`. Where a file's own margin is wide, its box is larger than the
56 × 32 slot, and negative margins keep the layout to the slot (`slotMargin()`).

The treatments:

- 36 are as delivered.
- 18 are drawn black (`brightness(0)`): white files, Tesla's `currentColor` T, and Volvo's favicon,
  which turns white in dark mode.
- 6 are multiplied: files with a mark on opaque white (Porsche, Nissan, Subaru, Peugeot,
  Volkswagen, smart).
- 2 are tinted: Hyundai `#002C5F` and Škoda `#0E3A2F`.

Sources, edits, treatments and hashes are in `LOGOS.md`.

The check ran on 24/12/2026 against the dev stack behind Caddy (:8740): Vite with HMR, and the API
on the dev database (901 vehicles).

## The files

- `live.sh` → `live.txt`, through Caddy:
  - §1: all 62 files in `public/logos/cars/` answer 200 with their right type. Each served file is the
    same as the one on disk, and its sha256 matches `LOGOS.md`: "0 not as recorded".
  - §2: `public/logos/cars/` and the approved mockup's `logos/` hold the same 62 files, byte for byte.
  - §3: one vehicle of each make, from the dev database through `/api/v1/vehicles?ids=…`:
    - 65 vehicles, in 65 spellings.
    - All of them are known to `logos.json`, which has 64 makes: "Opel" and "Opel / Vauxhall" are
      both Opel.
  - §4: the page as it is, the fleet's 23 models, at 1440 and 390:
    - 23 rows and 18 makes. Each row's name, file, box, margin, treatment and `alt` are as recorded.
    - No horizontal overflow. The only failed request is `/api/v1/handover/points` (404), as
      expected until Φ4-T2.
    - The two tint filters sit in an `aria-hidden` SVG.
    - The logo takes at most 32 px of the layout.
  - §5: every make. The fleet's request is answered, in Playwright only, with the 65 vehicles of §3:
    - 65 rows and 64 makes, all as recorded, at both widths.
    - One line per make, with its box, margin, treatment, and the colour most of its pixels are
      painted in.
  - Row heights:
    - At 1440, every row is 99.59 px (set by the curve cell, 66.59 px) or 88.39 px (set by the time
      cell, 55.39 px). The logo never sets a row's height.
    - Sono and e.GO, with no logo, are 99.59 px, as tall as rows with a logo.
    - At 390, rows are 153.64 or 142.44 px. Where a long model name wraps (67.3 px), they are 163.69
      or 174.89 px.
  - Multiplied logos, by the share of pure white in their box:
    - On the white page, with the blend on and off: Porsche 69 and 69 %, Nissan 79 and 79, Subaru 68
      and 68 (64 and 64 at 390), smart 61 and 61, Peugeot 43 and 45, Volkswagen 35 and 39.
    - With the rows painted `--signal` (`#ffd000`, the search list's active fill), the share is 0 %
      for all six with the blend on.
    - With the blend off on `--signal`, the files' own white shows: smart 34, Volkswagen 39,
      Peugeot 45, Subaru 68 (64 at 390), Porsche 69, Nissan 79.
- `live-1440-fleet.png` (1320 × 3158) and `live-390-fleet.png` (390 × 4531): the fleet section as it
  is.
- `live-1440-all-makes.png` (1224 × 6441) and `live-390-all-makes.png` (358 × 9941): the 65 rows of
  §5.
  - They are taken in bands from the top of the page, so the sticky header covers no row.
- `live-1440-audit.json` and `live-390-audit.json` (with the ARIA snapshots `live-*-aria.yml`): from
  `AXE=… node design/tools/audit.cjs <w> …`, axe-core 4.14.1.
  - **0 axe violations** at both widths.
  - The counts are those of the last audit, step 1b's (`docs/evidence/f4-fleet-fixes/`):
    - 38 rules pass. That is one more than on 23/12 in `docs/evidence/f4-car-logos/`, because
      audit.cjs has run the WCAG 2.2 AA rules (target-size) since step 1b.
    - The Tab walk has 55 stops at 1440 and 49 at 390, with no problems.
    - axe could not decide colour contrast on 9 nodes at 1440 and 5 at 390. These are the same nodes,
      and none of them is a logo.
  - Every image has `alt`. Nothing is left moving, there is no overflow, and there are no errors.
  - `under24` holds 12 targets at 1440 and 10 at 390. All are the fleet's model-name buttons, 21 px
    tall. Each is at least 49.9 px clear of the next, so all pass 2.5.8's spacing test.
  - Until «Όλα τα μοντέλα (23)» is pressed, the fleet lists the 12 models that charge fastest.
    Task A corrected the models' curves and names, and that changed which twelve they are.
  - At 390, two of today's names wrap, so their buttons are taller than 24 px: Tesla Model Y Long
    Range AWD Launch Series and Volvo EX30 Single Motor Extended Range. That leaves 10 targets,
    against 11 in 1b, where only the Tesla wrapped.
  - The Tab walk's three «Ξαναδοκιμάστε» buttons are the 404 of `/handover/points`, shown in the
    planner, the slip and the points table.
- `search/`: `design/tools/shot-planner-search.cjs` at 1440 and 390, 14 states each. It runs the
  approved combobox mockup against the live API, with the 62 files, and writes `<w>-report.json`.
  - **0 axe violations in every state**: 18 to 22 rules pass, and colour contrast is undecided on 1
    to 4 nodes.
  - Keys: Tab goes into the input and out to the battery field. Escape keeps the chosen vehicle, Enter
    picks Kona Electric 39 kWh, and the retry button is in the tab order.
  - Errors: the 404 of `/api/v1/handover/plan` (Φ4-T2), and the deliberate 500 for «ioniq 5» (the
    `error` state).
  - `nologo` types «sono»: Sono's row, with an empty slot. CUPRA was this state's make before Task B
    gave it a file.
  - `none` types «ioniq 9»: «Κανένα μοντέλο για «ioniq 9».», with its explanation. When the mockup
    was approved, it typed «corsa». Task A (d521986) then named two Opel rows Corsa Electric.
  - `multiply` (new) types «porsche» and presses Down. On the active row's yellow, Porsche's file
    takes the row's colour:
    - In `1440-multiply.png`, a 40 × 48 crop of the crest on the active row (`40x48+465+356`) has
      0 pure-white pixels.
    - The same crop on the idle row below (`40x48+465+494`) has 513.
  - The approved shots in `design/mockup-planner-search/` were not overwritten.
- `test.txt`: 315 Python unit tests and 210 web tests, all passed.
  - `logos.test.ts` checks every make against the mockup's `logos.json` and `bounds.json`, and the
    spellings.
  - It checks which makes are drawn black, multiplied and tinted.
  - It checks that every mark stays inside the slot when its box is centred, and the margins of
    `slotMargin()`.
  - It checks that `public/logos/cars/` holds exactly the 62 files, with no orphans, and that every
    file's sha256 is the one in `LOGOS.md`.
  - `fleet.test.ts` covers the five new spellings.
  - `Fleet.test.tsx` checks XPENG's logo, Porsche multiplied with the margin `-7.75px 0px`, and
    Sono's empty slot.
- `test-int.txt`: 209 integration tests against Postgres and Redis, all passed.
- `lint.txt`: `make lint`, exit 0.
  - The web build exits 0, and `dist/logos/cars/` holds the 62 files, with the same names as
    `public/`.
  - The 1,157 kB basemap chunk warns, from MapLibre, as before.

## A bug the live check found

The global reset in `apps/web/src/styles/global.css`, as in the approved mockup's `styles.css`, caps
every image at `max-width: 100%`.

- Nine boxes are wider than the 56 px cell: DS 69 px; Subaru and GWM 64.5; CUPRA 60; Honda 58;
  Genesis 57; XPENG, BYD and Jaguar 56.5.
- The cap shrank each of these boxes to 56 px, and `object-fit: contain` shrank the mark with it. These
  marks came out smaller than the rest.
- jsdom does no layout, so the unit tests could not see it. §5 compares each drawn box with
  `bounds.json`, and it did.

`.logo` in `Fleet.module.css` and `.ps-logo img` in the combobox mockup now set `max-width: none`.
The slot's negative margins keep the layout at 56 × 32.

## Notes

- StrictMode mounts the page twice in development, and the first mount's 6 requests are cancelled.
  live.sh counts them apart from failures.
- The table of §5 is real database rows, routed to the page in Playwright. The page itself still lists
  the fleet's 23 models.
- On the white page, `multiply` changes nothing visible (the numbers above). It matters on a coloured
  fill, such as the search list's active row.
- The search runs in the mockup. The planner search is built into `apps/web` in Task C.

## What changed

- `apps/web/public/logos/cars/`: the 62 makers' files, identical to
  `design/mockup-car-logos-all/logos/`.
  - `fiat.svg` and `nissan.svg` are gone; the makers' files are `fiat.png` and `nissan.png`.
  - `ford`, `opel`, `polestar`, `tesla` and `volvo.svg` are now the makers' files.
- `apps/web/src/lib/logos.ts`: `CAR_LOGOS` for the 62 makes, the `multiply` treatment, `CAR_SLOT` and
  `slotMargin()`.
- `apps/web/src/lib/fleet.ts`: `BRAND_NAMES` has MAXUS, OMODA, VinFast, VOYAH, and Opel for
  "Opel / Vauxhall".
- `apps/web/src/components/Fleet/`:
  - Each logo's margin comes from `slotMargin()`.
  - Multiplied files have their own class, and the logo is not capped at 100 %.
  - A make with no file keeps an empty slot.
- `LOGOS.md`: the source, treatment and sha256 of each of the 62 files, the edits (a) to (e), and the
  refusals that were not worked around.
- `design/mockup-car-logos-all/`: the owner's answers, the six emblems, MAXUS's half, and the 4K sheet
  and crops taken again.
- `design/mockup-planner-search/`:
  - `combobox.js` and `combobox.css` carry the 62 files, the spellings and the treatments.
  - The README has the `multiply` state, Sono for `nologo` and «ioniq 9» for `none`.
- `design/tools/`: `logo-bounds.cjs`, `shot-car-logos-all.cjs` and `shot-planner-search.cjs`.
