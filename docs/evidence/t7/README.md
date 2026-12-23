# T7 evidence: the networks table and the drivers section

Captured 2026-12-17 with `design/tools/shot-home.cjs` (headless Chromium 1255 with
SwiftShader) against the dev stack behind Caddy on :8740. The design is two sections of
`design/mockup-approved/`: «Όλα τα δίκτυα σε έναν χάρτη» (`#networks`) and «Ο οδηγός ξέρει από
πριν πού θα φορτίσει» (`#drivers`). Their loading and failure states follow
`design/mockup-states/`, the board (T5) and the fleet list (T6): placeholders in the real
columns, motion only while something is coming, one sentence on what is missing and one retry.

| File | State | API |
|---|---|---|
| `live-1440-networks.png`, `live-390-networks.png` | everything fails: the stamp is two still ruled lines; the table says "the network table is still blank", what fills it, one retry, over four ghost rows standing still as dashed outlines in the real columns; the strongest chargers say what is missing, one retry, five dashed places | live (`/networks`, `/stations/summary`, `/meta` answer 404) |
| `loading-1440-networks.png`, `loading-390-networks.png` | all three on their way: the stamp's lines breathe, «Φορτώνουν τα δίκτυα…» over sweeping ghost rows, «Φορτώνουν οι σταθμοί…» over sweeping places | fixture, `--hold=/networks,/stations/summary,/meta` |
| `live-1440-drivers.png`, `loading-1440-drivers.png` | the drivers' figures before the summary: the three labels over a ruled blank each, still when failed, breathing while loading; no second failure message (it is said once, beside the strongest chargers) | live; fixture with `--hold` |
| `networks-1440.png`, `networks-390.png` | the table: twelve networks with the most stations first, logo, a bar scaled to the biggest network, stations, stations with DC, top power or «μόνο AC»; the other 21 on one line under it; the stamp; the five strongest chargers. At 390 the DC column and the bars drop out, as in the mockup | fixture |
| `drivers-1440.png`, `drivers-390.png` | the text, the three figures (DC ≥150 kW, DC ≥50 kW, CCS2 sockets) and the photo bleeding off the right edge; at 390 the photo comes first, full width | fixture |
| `networks-en-1440.png`, `drivers-en-1440.png` | the same under `/en`: English texts, number and date format. Station names and towns stay Greek because the fixture has no `name_en` | fixture, `--path=/en` |
| `reference-vs-app-390.png` | left the approved mockup (`design/reference-mobile-full.png`, y 7519, 390×1983), right the app's `#networks` | fixture |

The `#drivers` crops at 1440 are cut to the text column (660×823); the photo is the same in
every state. A forced 500 (`--fail=/networks,/stations/summary,/meta`) gives the same picture
as the live 404s, so it is not kept separately. The `#drivers` section is 823 px high in every
state, so nothing below it moves when the figures arrive.

Every run: map drawn, horizontal overflow 0, no page errors. The console shows only the
expected 404s from the missing Φ3 endpoints (live runs), the forced 500s (`--fail` runs) and
`ERR_ABORTED` from StrictMode's first mount in dev.

## Against the reference

All with `compare -metric AE -fuzz 8%`, same size crops:

| Crop | Reference | App | Pixels that differ |
|---|---|---|---|
| `#networks`, 1440 | desktop, y 5361, 1440×1216 | `networks-1440.png` | 12,600 of 1,751,040 (0.72%) |
| `#drivers`, 1440 | desktop, y 6577, 1440×823 | `drivers-1440.png` | 7,674 of 1,185,120 (0.65%) |
| table, 390 | mobile, y 7929, 390×800 | `networks-390.png`, y 437 | 4,158 of 312,000 (1.3%) |
| strongest, 390 | mobile, y 8969, 390×380 | `networks-390.png`, y 1477 | 1,815 of 148,200 (1.2%) |
| `#drivers`, 390 | mobile, y 9476, 390×967 | `drivers-390.png` | 8,720 of 377,130 (2.3%) |

- At 1440 the numbers, headers, logos and bars sit within 1 px of the reference; what is left
  is anti-aliasing.
- On mobile the table starts 27 px lower than in the reference, so the 390 crops of the app
  are taken 27 px lower. The approved N4 `networks.text` (ΜΥΦΑΗ, «το εθνικό μητρώο φόρτισης»)
  is one line longer than the mockup's OpenStreetMap text.
- The stamp reads the approved N4 text, «Στοιχεία ΜΥΦΑΗ, τελευταία ενημέρωση …», where the
  mockup reads «Στοιχεία OpenStreetMap της …».
- In the line under the table, networks with the same count keep the order `/networks` gives
  them. The fixture follows the desktop reference; the mobile reference orders a few ties
  differently (e.g. ΗΡΩΝ Pulse and Zap Taxi Club, 4 each).

## Columns that do not move

An auto table shares its width by content, the ghost rows and the line under the table
included, so the column headers moved by about 20 px when the networks came in. Measured with
Playwright (th widths in px; name, stations, DC, top power):

```
before   1440 data 209 307 103 149    hold 187 307 104 170
         390  data 143  96   - 118    hold 131  88   - 139
after    1440 data/hold/fail 209 307 103 149  (27.2 / 40.0 / 13.4 / 19.4 %)
         1100 data/hold/fail 174 255  85 124
         768  data/hold/fail 226 276   - 205  (32 / 39 / - / 29 %)
         390  data/hold/fail 143  97   - 118  (40 / 27 / - / 33 %)
```

Every column but the name now has a width per breakpoint (`Networks.module.css`). Two smaller
fixes came with it: the mobile status message lines up with the column (its padding no longer
overrides the narrow one), and with the bars hidden at 560 px and below, a ghost number starts
its cell as the real number does.

## Fixture values

`--fixture` answers:

- `/networks`: the reference's twelve networks with their stations, stations with DC and top
  power (nrg incharge 1,082 / 239 / 500 kW … ChargePlus 35 / 0 / AC only), and the 21 named in
  its line under the table, with `fx-other-*` slugs.
- `/stations/summary`: 4,591 stations, 195 with DC ≥150 kW, 883 with DC ≥50 kW, 2,260 CCS2
  sockets, and the reference's five strongest chargers.
- `/meta`: ΜΥΦΑΗ, 4,591 stations, updated 2026-12-16 12:32 UTC. The time is made up: the
  reference prints none.

These values are read off the reference image for layout only; they are not live data.

## Accessibility

- The table has a visually hidden caption («Δίκτυα φόρτισης στην Ελλάδα, με αριθμό
  σταθμών») and column headers with `scope="col"`. At 860 px and below the DC column is
  hidden.
- A network's logo has the network's name as its `alt`; a network without a logo is shown by
  name. The bars are hidden from screen readers; the number beside them is read.
- A network's website becomes a link only when it is an `http(s)` address, and opens with
  `target="_blank" rel="noopener noreferrer"`.
- The strongest chargers are an `aside` labelled by their heading, with `aria-busy` and a
  polite live status before the data.
- The table has `aria-busy` and a polite live status; the retry is disabled while the request
  runs.
- The stamp's blank lines, the ghost rows and places, and the drivers' blank figures are
  hidden from screen readers. The summary's failure is said once, in the strongest chargers,
  not again under the drivers' figures.
- The photo has its own `alt`. Focus uses the global `:focus-visible` ring.

## Tests and build

- `Networks.test.tsx`, 14 tests:
  - the order, the headers, the numbers, «μόνο AC» and the line under the table;
  - logos (white ones in black), names without logos, links only for web addresses, the bars;
  - loading, failure and retry, an empty list, no line when every network has a row;
  - the stamp: text and Greek time, breathing blanks, still blanks on failure;
  - the strongest chargers: the list, loading, failure and retry, an answer without a list;
  - `/en`.
- `Drivers.test.tsx`, 5 tests: the text, figures and photo; a figure left out when the summary
  lacks it; breathing blanks; still blanks and no second message on failure; `/en`.
- Whole suite: 16 files, 179 tests passed. `pnpm typecheck` is clean and `pnpm build` passes,
  with the existing chunk-size warning.

## Copy awaiting approval

Approved unchanged on 23/12/2026.

| Key | Ελληνικά | English |
|---|---|---|
| `networks.failTitle` | «Ο πίνακας των δικτύων είναι ακόμη κενός.» | "The network table is still blank." |
| `networks.failText` | «Συμπληρώνεται μόλις φορτωθούν τα δίκτυα: σταθμοί, σταθμοί με DC και μέγιστη ισχύς.» | "It fills in once the networks load: stations, stations with DC and top power." |
| `networks.strongLoading` | «Φορτώνουν οι σταθμοί…» | "Loading stations…" |
| `networks.strongFail` | «Η λίστα συμπληρώνεται μόλις φορτωθούν οι σταθμοί και η ισχύς τους.» | "The list fills in once the stations and their power load." |
