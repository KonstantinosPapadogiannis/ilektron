# T5 evidence: the handover points board

Captured 2026-12-17 with `design/tools/shot-home.cjs` (headless Chromium 1255 with
SwiftShader) against the dev stack behind Caddy on :8740. The design is the «Σημεία
παράδοσης» section of `design/mockup-approved/`. Its loading and failure states follow the
language of `design/mockup-states/`, which designs the planner and the slip but not the board.

| File | State | API |
|---|---|---|
| `live-1440-points.png`, `live-390-points.png` | the points fail: "the board is still blank", what fills it, one retry; four ghost rows stand still as dashed tiles and dotted name lines, fading down the board | live (`/handover/points` answers 404) |
| `loading-*-points.png` | the points are on their way: "Φορτώνει ο πίνακας…", the ghost tiles sweep, the name lines breathe | live, `--hold=/handover/points` |
| `board-*-points.png`, `board-1440-full.png`, `board-390-full.png` | the board: ten points, airport codes, counts on split-flap tiles, a plan button per row; at 390 only the chargers column | fixture |
| `board-en-*-points.png` | the same under `/en`: English names, texts and number format | fixture, `--path=/en` |

The `-points` crops start under the section photo; the full pages show it. `board-1440-full.png`
is reduced to 256 colours to stay under the repository's 1 MB file limit; the crops are in full
colour.

Every run: map drawn, horizontal overflow 0, no page errors or warnings. The console shows
only the expected 404s from the missing Φ3 endpoints and `ERR_ABORTED` from StrictMode's
first mount in dev.

## Fixture values

`--fixture` answers `/handover/points` with the ten points and counts of the reference board
(`design/reference-desktop-full.png`), read off the image. The English names are plain
translations for the `/en` shots. These values are for layout only; they are not live data.

## Counters

- The tiles read 0 until the rows are in and the board is in view (IntersectionObserver with
  a 35% bottom margin, since a board taller than the viewport never reaches the mockup's 35%
  threshold). Then each tile turns through the digits and lands on its own, with the
  mockup's timing: 70 ms a turn, each row 80 ms and each column 140 ms later.
- Screen readers get each count in words from the start ("116 φορτιστές").
- Under reduced motion, or without IntersectionObserver, the tiles show the counts at once.
- The script waits 2.5 s after scrolling, so the shots show the landed counts.

## Board → plan

A row's «Πλάνο» goes through the planner: the form switches to that point, the slip plans
it and takes focus. Checked in Chromium with the fixture at 1440 and 390, by focusing
Piraeus's button and pressing Enter (same result at both widths):

```
focus ring on the board button: rgb(255, 208, 0) solid
slip (#plan) focused: true, its top at 80 px, under the 68 px header
point select: piraeus-port
plan requests: ath-airport (on load), piraeus-port
last request: { vehicle_id: f971d26b-…, soc_from: 20, soc_to: 80, radius_km: 15, limit: 6, point: piraeus-port }
page errors: none
```

There is no screenshot of it: the fixture answers every plan with the airport's, so the slip
would show Piraeus over the airport's stations. `Home.test.tsx` ("plans the point picked on
the board and brings the slip into view") covers the same flow.

## Tests and build

- `PointsBoard.test.tsx`, 7 tests: rows with codes, counts in words and on tiles, and the
  plan button; ghost rows while loading; failure and retry; an empty list; `/en`; counters
  at 0 until seen, then the timing of the turns; reduced motion.
- Whole suite: 13 files, 150 tests passed. `pnpm typecheck` clean, `pnpm build` passes.

## Copy

`points.failTitle` «Ο πίνακας είναι ακόμη κενός.» / "The board is still blank." and
`points.failText` «Συμπληρώνεται μόλις φορτωθούν τα σημεία παράδοσης και οι φορτιστές γύρω
τους.» / "It fills in once the handover points and the chargers around them load." are new:
`design/mockup-states/` has no failure state for the board. Approved unchanged on
23/12/2026.
