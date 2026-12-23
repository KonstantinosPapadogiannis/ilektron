# Fleet fixes (step 1b)

The fixes of `design/mockup-fleet-1b/` (approved 23/12/2026, both questions answered yes),
on the real page:

- Citroën shows its emblem alone, cut from the maker's file, in a 26 × 32 box.
- The makes are written as their makers write them: **Škoda**, **Mercedes-Benz**, **MINI**,
  where Open EV Data writes `Skoda`, `Mercedes` and `Mini`. smart stays lowercase. The
  database keeps the source's spelling.
- The map's © OpenStreetMap credit is a 24 px tall target (WCAG 2.2 2.5.8).
- The fleet's model-name buttons (21 px tall) are unchanged: they pass 2.5.8's spacing
  exception, as measured in the mockup and again here.

The check ran on 23/12/2026 against the dev stack behind Caddy (:8740): Vite with HMR,
the API on the dev database, and the 23 curated Open EV Data models.

## The files

- `live-<w>-fleet.png`, `live-<w>-rows.png`, `live-<w>-credit.png` (1440 and 390), with
  `live-<w>.json`: from `design/tools/shot-fleet-1b.cjs <w> live-<w> --variant=today`, which
  is the page as it now is.
  - `compare -metric AE` against the approved `design/mockup-fleet-1b/fleet-<w>-after-*.png`
    gives **0 pixels** different for all six: the section (1320 × 3035 and 390 × 4387), the
    four changed rows at 2x, and the map's corner at 2x.
  - The table has 23 rows and 18 makes, and no horizontal overflow. Citroën's box is
    26 × 32 and the OSM credit 123 × 24.
  - The only failed request is `/api/v1/handover/points` (404), as expected until Φ4-T2.
- `live.sh` → `live.txt`: through Caddy.
  - §1: `citroen.png` answers 200 as `image/png`, 318 × 394. Its sha256 matches `LOGOS.md`,
    and it is identical to the mockup's file.
  - §2, at 1440 with every model listed: each row's make, logo and plan button.
    - No row is left in Open EV Data's spelling. The plan buttons are named, for example,
      «Πλάνο φόρτισης για Škoda Enyaq 85».
    - The planner's groups read Mercedes-Benz, MINI and Škoda.
  - §2, axe-core 4.14.1's `target-size` rule with every model listed: 0 violations at
    both widths (67 nodes pass at 1440, 61 at 390).
- `live-1440-audit.json` and `live-390-audit.json` (with the ARIA snapshots
  `live-*-aria.yml`): from `AXE=… node design/tools/audit.cjs <w> …`, axe-core 4.14.1.
  The audit now runs WCAG 2.2 AA too, which adds `target-size`.
  - **0 axe violations** at both widths, with 38 rules passing.
  - The Tab walk has 55 stops at 1440 and 49 at 390, with no problems.
  - Every image has `alt`. Nothing is left moving, and there is no overflow.
  - axe could not decide colour contrast on the same nodes as before this step (9 at 1440,
    5 at 390). None of them is a logo or a make's name.
  - `under24` holds only the fleet's model-name buttons, and each passes 2.5.8's spacing
    test (`spaced: true`; the nearest other target is 44.3 px away at 1440 and 103 px at
    390). The OSM credit is no longer in it; at 123 × 24 it is listed only in `under44`
    (2.5.5, AAA).
- `test.txt`: 233 Python unit tests and 208 web tests, all passed. The new web tests:
  - `fleet.test.ts` checks that `brandName()` writes Škoda, Mercedes-Benz and MINI and
    leaves every other make as the data spells it. It also checks that the planner's
    groups use the makers' names, sorted by full name.
  - `Fleet.test.tsx` checks each renamed make's row: its name, its plan button's name and
    its logo. It also checks Citroën's 26 × 32 box.
  - `logos.test.ts` checks Citroën's box and the new file's sha256 against `LOGOS.md`.
- `test-int.txt`: 206 integration tests against Postgres and Redis, all passed.
- `lint.txt`: `make lint`, exit 0. `pnpm build` also passes.

## What changed

- `apps/web/public/logos/cars/citroen.png`: the emblem, 318 × 394, cut from the file
  citroen.com serves. The crop, the source's URL and both hashes are in `LOGOS.md`.
- `apps/web/src/lib/logos.ts`: Citroën's box is 26 × 32.
- `apps/web/src/lib/fleet.ts`:
  - `brandName()` maps the three makes.
  - `vehicleName()` and `groupByBrand()` use it, so the planner's list, the slip and the
    plan buttons follow.
- `apps/web/src/components/Fleet/Fleet.tsx`: the make above each model and the names in the
  comparison use `brandName()`.
- `apps/web/src/components/Slip/Slip.module.css`: the credit link is at least 24 px tall,
  with its 8 px side padding moved from the strip onto the link.
- `design/tools/audit.cjs`: axe also runs the WCAG 2.2 AA rules.
- `design/tools/shot-fleet-1b.cjs`: it finds the changed rows by either spelling, so it
  still runs now that the page writes the makers' names.
