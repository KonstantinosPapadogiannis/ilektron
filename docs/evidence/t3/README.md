# T3 evidence: hero, planner, sticker, header and footer

Captured 2026-12-16 with `design/tools/shot-home.cjs` (headless Chromium 1255,
device scale factor 1) against the dev stack behind Caddy on :8740.

| File | What it shows |
|---|---|
| `compare-1440.png` | 1440×900 fold: reference · T3 with fixture API · T3 with the live API |
| `compare-390.png` | 390×844 fold: the same three; the planner sits below the fold at this width |
| `footer-1440.png` | bottom of `design/reference-desktop-full.png` above, T3 footer below |
| `footer-390.png` | bottom of `design/reference-mobile-full.png` left, T3 footer right |
| `home-1440-en-fixture.png` | `/en`, full page, fixture API |
| `home-390-live.png` | `/`, full page at 390, live API |

## Fixture and live

- **Live.** `/handover/points`, `/vehicles` and `/stations/summary` do not exist yet
  and answer 404 `application/problem+json`. The planner shows `common.loadFail` with
  a retry button and disables both selects; the sticker shows `common.loadFail`
  without a number.
- **Fixture.** `--fixture` answers those three endpoints with the values the
  reference screenshot shows (one handover point, Tesla Model Y Long Range AWD, a
  total of 4591). It exists for layout comparison only: these are not live data.

## Differences from the reference

1. **Sticker copy.** `hero.sticker` is the N4 text approved on 2026-12-16. It runs to
   three lines instead of two, so the sticker grows upward by about 18 px at 1440;
   its bottom edge does not move.
2. **Vehicle name.** The reference cuts "Tesla Model Y Long Range AW…"; the fixture
   name fits. The mockup joins brand, model and variant the same way, so the cut
   depends on the variant string in the data, not on the layout.
3. **Footer data column and legal text.** ΜΥΦΑΗ, Open EV Data, OpenStreetMap,
   Protomaps and Unsplash, with the N4 `footer.dataLegal` and `footer.live` texts.
   The reference predates the ΜΥΦΑΗ source and the Protomaps basemap (ADR 0003) and
   lists Stadia Maps and OpenMapTiles.
4. **Heading.** Not a difference: `home.h1a`, `h1b` and `h1c` are three block lines
   as in the mockup. The third is wider than the column at both widths and wraps, so
   the mockup, the F0 shell and T3 all show four visual lines.

## Checks

- Horizontal overflow is 0 at 1440 and 390, in Greek and English, live and fixture.
- No console errors other than the expected 404s in live mode.
- In dev each API request first appears as `ERR_ABORTED`: React StrictMode mounts
  effects twice and React Query aborts the first request through its signal. A
  production build sends each request once.

## Commands

```sh
cd apps/web && pnpm -s exec vitest run && pnpm build
node design/tools/shot-home.cjs 1440 "$OUT/live-1440"
node design/tools/shot-home.cjs 1440 "$OUT/fixture-1440" --fixture
node design/tools/shot-home.cjs 390 "$OUT/fixture-390" --fixture
node design/tools/shot-home.cjs 1440 "$OUT/en-fixture-1440" --fixture --path=/en
```
