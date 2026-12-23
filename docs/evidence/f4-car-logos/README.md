# The makers' own car logos in the fleet table

Variant B of `design/mockup-car-logos/` (approved 23/12/2026), on the real page. Each make
shows its maker's file, kept as delivered, in its own colour:

- BMW, Volkswagen and Kia keep their blue. Dacia keeps its khaki tile.
- Citroën keeps the emblem over the name.
- The white originals of Audi, Jeep and Mercedes-Benz are drawn black.
- Hyundai is drawn in `#002C5F` and Škoda in `#0E3A2F`, through an SVG filter. Neither
  file has a colour of its own.

Each mark gets the same visual area, in a 56 px column. Tesla and Volvo keep their
simple-icons glyphs: tesla.com and volvocars.com answer 403, and the block was not worked
around. Their files have to be supplied by hand. Sources, treatments and hashes are in
`LOGOS.md`.

The check ran on 23/12/2026 against the dev stack behind Caddy (:8740): Vite with HMR,
the API on the dev database, and the 23 curated Open EV Data models.

## The files

- `live-1440-fleet.png` and `live-390-fleet.png`: the fleet section with every model
  listed, from `design/tools/shot-car-logos.cjs <w> <out> --variant=today`, which is the
  page as it now is.
  - `compare -metric AE` against the approved `design/mockup-car-logos/fleet-<w>-b.png`
    gives **0 pixels** different at 1440 (1320 × 3035) and at 390 (390 × 4387).
  - The table has 23 rows and 18 makes, and no horizontal overflow.
  - The only failed request is `/api/v1/handover/points` (404), as expected until Φ4-T2.
- `live.sh` → `live.txt`: through Caddy.
  - §1: all 23 files in `public/logos/cars/` answer 200 with the right type (18 SVG,
    5 PNG). Each served file is the same as the one on disk, and its sha256 matches
    `LOGOS.md`.
  - §2: the 16 makers' files in `public/` are identical to the ones in the mockup.
  - §3: every logo as Chromium draws it, with the `<img>` box, `alt=""`, the computed
    filter and the colour most of its pixels are painted in:
    - Hyundai `#002C5F` and Škoda `#0E3A2F`. Their filters sit in an `aria-hidden` SVG
      inside the section.
    - Volkswagen `#001E50`, BMW `#0066B1`, Kia `#05141F`, Dacia `#646B51`.
    - Audi, Jeep and Mercedes `#000000`, through `brightness(0)`.
    - The boxes match `CAR_LOGOS` in `apps/web/src/lib/logos.ts`.
- `live-1440-audit.json` and `live-390-audit.json` (with the ARIA snapshots
  `live-*-aria.yml`): from `AXE=… node design/tools/audit.cjs <w> …`, axe-core 4.14.1.
  - **0 axe violations** at both widths, with 37 rules passing.
  - The Tab walk has 55 stops at 1440 and 49 at 390, with no problems.
  - Every image has `alt`. Nothing is left moving, and there is no overflow.
  - axe could not decide colour contrast on 9 nodes at 1440 and 5 at 390. None of them
    is a logo: they are the two «i» marks, the planner's vehicle select, the OSM credit,
    and either the planner's facts labels (1440) or a hero line that overlaps another
    element (390).
  - `under24` lists the fleet's model-name buttons (21 px tall, `.name`, unchanged by
    this step) and the OSM link.
- `test.txt`: 233 Python unit tests and 203 web tests, all passed. The new web tests:
  - `logos.test.ts` checks each entry's file, box and treatment.
  - It also checks that exactly Audi, Jeep and Mercedes are drawn black, and that only
    Hyundai and Škoda are tinted.
  - It checks that every box fits the 56 px slot, and that `public/logos/cars/` holds
    exactly the 23 files, with no orphans.
  - It checks that every file's sha256 is the one in `LOGOS.md`.
  - `Fleet.test.tsx` checks that each logo is drawn in its own box: Audi black, Hyundai
    through its filter, Citroën as delivered. It also checks that the filter is rendered
    once, hidden from assistive technology.
- `test-int.txt`: 206 integration tests against Postgres and Redis, all passed.
- `lint.txt`: `make lint`, exit 0.

## What changed

- `apps/web/public/logos/cars/`: the 16 makers' files in place of their simple-icons
  glyphs. Five are PNG now (Volkswagen, Peugeot, Dacia, Jeep, Citroën), so their `.svg`
  files are gone. Tesla, Volvo, Opel, Polestar, Nissan, Ford and Fiat remain simple-icons
  files.
- `apps/web/src/lib/logos.ts`: `CAR_LOGOS` records each make's file, its box and its
  treatment (`light`, `tint`). `carLogo()` replaces `carLogoSrc()`.
- `apps/web/src/components/Fleet/`:
  - The logo column is 56 px.
  - Each `<img>` has its own width and height, and the white ones are drawn black.
  - The table renders the tint filters once, in a hidden SVG.
- `LOGOS.md`: the source, treatment and hash of every file.
- `design/tools/logo-bounds.cjs`: `--keys=` also measures files that are not in
  `logos.json`. Opel, Polestar, Nissan, Ford and Fiat were measured this way. Without
  it, the output is the committed `bounds.json`.
