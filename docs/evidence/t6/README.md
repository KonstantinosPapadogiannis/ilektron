# T6 evidence: the fleet models list

Captured 2026-12-17 with `design/tools/shot-home.cjs` (headless Chromium 1255 with
SwiftShader) against the dev stack behind Caddy on :8740. The design is the «Κάθε μοντέλο
φορτίζει αλλιώς» section (`#fleet`) of `design/mockup-approved/`. Its loading and failure
states follow the language of `design/mockup-states/` and the board's (T5): placeholders in
the real columns, motion only while something is coming, one sentence on what is missing and
one retry.

| File | State | API |
|---|---|---|
| `live-1440-fleet.png`, `live-390-fleet.png` | the models fail: "the model list is still blank", what fills it, one retry; the comparison is four dotted lines; four ghost rows stand still as dashed outlines in the real columns, fading down the list | live (`/vehicles` answers 404) |
| `loading-*-fleet.png` | the models are on their way: «Φορτώνουν τα μοντέλα…», the ghost rows sweep, the comparison's dotted lines breathe | fixture, `--hold=/vehicles` |
| `fleet-1440.png`, `fleet-390.png` | the list: twelve models quickest first with logo, battery, max DC, DC curve (dashed and labelled when it is an estimate), and minutes and km of range for 20→80% at 150 kW; the comparison sentence; «Όλα τα μοντέλα (13)». At 390 the battery and DC columns drop out, as in the mockup | fixture |
| `fleet-en-1440.png` | the same under `/en`: English texts and number format | fixture, `--path=/en` |
| `fleet-1440-unfolded.png` | the list unfolded: the thirteenth model and «Λιγότερα μοντέλα», focused | fixture |
| `fleet-1440-focus.png` | keyboard focus on a model's name | fixture |
| `reference-vs-app-390.png` | left the approved mockup (`design/reference-mobile-full.png`, y 4733–7519), right the app | fixture |

A forced 500 (`--fail=/vehicles`) gives the same picture as the live 404 at both widths, so it
is not kept separately. All crops are in full colour.

Every run: map drawn, horizontal overflow 0, no page errors. The console shows only the
expected 404s from the missing Φ3 endpoints (live runs), the forced 500s (`--fail` runs) and
`ERR_ABORTED` from StrictMode's first mount in dev.

## Against the reference

- Desktop: `fleet-1440.png` against `design/reference-desktop-full.png` cut at x 60, y 3332,
  same size (1320×2029): 10,939 of 2,678,280 pixels differ by more than 8% (0.41%).
- Mobile: `fleet-390.png` against `design/reference-mobile-full.png` cut at y 4733 (390×2786):
  9,833 of 1,086,540 (0.90%).
- What differs: anti-aliasing in the comparison sentence and along the curves, and the
  button's count. Row heights, columns, logos, curves, minutes and ranges line up.
- The button reads (13) where the reference reads (23). The reference lists 23 models; the
  fixture has only the 13 the reference shows. In the app the count is the length of the
  list `/vehicles` returns.

## Fixture values

`--fixture` answers `/vehicles` with the reference's twelve rows and the Dacia Spring its
comparison names. Battery, max DC and range are read off the reference image. The minutes are
not given: the app works them out (`src/lib/charging.ts`, 1% steps capped by the charger), so
each curve follows the reference sparkline and is set to give its minutes and order: 13, 15,
17, 18, six at 19, two at 20, and 30 for the Dacia. The EX30's estimated curve sits at
124–130 kW under its 153 kW maximum, as the reference draws it. The Tesla Model Y and the
Dacia carry the Open EV Data ids the comparison looks for (`COMPARE` in `src/lib/fleet.ts`);
the others have `fx-` ids. These values are for layout only; they are not live data.

## List → plan

A model's name goes through the planner: the form switches to that model, the slip plans it
and takes focus. Checked in Chromium at 1440 with the fixture, by focusing the Citroën e-C4's
name and pressing Enter, then unfolding and folding the list from the keyboard:

```
focus ring on the name: :focus-visible, 3px solid rgb(0, 0, 0), underlined
plan requests after Enter: fx-citroen-e-c4
vehicle select: Citroën e-C4; slip «Όχημα»: Citroën e-C4
focus: section#plan, its top at 80 px, under the header
«Όλα τα μοντέλα (13)» → 13 rows, aria-expanded true
«Λιγότερα μοντέλα» → 12 rows, aria-expanded false, the button keeps focus and stays in view
page errors: none
```

There is no screenshot of the slip: the fixture answers every plan with the airport's Tesla
plan, so it would show the Citroën over another car's minutes. `Home.test.tsx` ("plans the
model picked in the fleet list and brings the slip into view") covers the same flow.

## Accessibility

- An ARIA table with column headers. At 860 px and below the battery and DC columns are
  hidden and the header row is visually hidden, but still read.
- Each name is a button read as «Πλάνο φόρτισης για Citroën e-C4».
- Car logos have `alt=""`; the brand is in text beside them.
- The time cell reads as one sentence, «19 λεπτά, +174 χλμ. αυτονομία»; the large number and
  the line under it are hidden from screen readers.
- The curve is hidden from screen readers; what it decides is in the minutes. Whether it needs
  its own text is left for the T9 review.
- Before the data: `aria-busy` on the table, a polite live status, one retry that is disabled
  while the request runs.

## Tests and build

- `Fleet.test.tsx`, 9 tests:
  - the rows quickest first, with headers, logos, estimated curves, minutes and range;
  - the comparison, left out when the figures do not bear it out;
  - names printed as text;
  - unfolding and folding, with focus and scroll;
  - loading, failure and retry, and an empty list;
  - `/en`.
- `Home.test.tsx`: a model picked in the list is planned and its slip takes focus.
- Whole suite: 14 files, 160 tests passed. `pnpm typecheck` is clean and `pnpm build` passes,
  with the existing chunk-size warning.

## Copy awaiting approval

Approved unchanged on 23/12/2026.

`fleet.failTitle` «Η λίστα των μοντέλων είναι ακόμη κενή.» / "The model list is still blank."
and `fleet.failText` «Συμπληρώνεται μόλις φορτωθούν τα στοιχεία των μοντέλων: μπαταρία, ισχύς
DC και καμπύλη φόρτισης.» / "It fills in once the models’ figures load: battery, DC power and
charging curve."
