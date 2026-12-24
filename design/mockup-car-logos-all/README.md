# Car logos and spellings for every make in the vehicles table (Task B)

A mockup, drafted 2026-12-24, for approval before anything in `apps/web` changes. The vehicles
table holds 901 rows in 64 makes. Today 23 of them have a logo, 7 of those 23 still from simple-icons.
This mockup gives 61 makes an official file and writes each make as its maker writes it.

| File | What |
|---|---|
| `logos-sheet-4k.png` | the whole sheet, 3840 px wide (1920 CSS px at 2x), from `index.html` |
| `fleet-crop.png` | part 1: every make as a fleet-table row, with a real model and the make's vehicle count |
| `search-crop.png` | part 2: every make as a planner-search option, at rest and active |
| `logos.json` | per make: file, treatment, source URL, page, edits, notes, the table's spellings, the spelling shown |
| `bounds.json` | `design/tools/logo-bounds.cjs --dir=design/mockup-car-logos-all`: the equal-area sizes |
| `survey/sites.json` | each site visited: final URL, HTTP status, title, case-sensitive spelling counts |
| `logos/` | the files, kept as delivered except for the two edits listed below |

Rebuild: `node design/tools/logo-bounds.cjs --dir=design/mockup-car-logos-all > design/mockup-car-logos-all/bounds.json`,
then `node design/tools/shot-car-logos-all.cjs`.

## How the files were found

Each maker's own site was opened in a visible browser (Playwright, headed, `DISPLAY=:0`) by
`design/tools/survey-makers.cjs`. It lists the logo candidates in the header, including inside
shadow roots, and the page's icons. `design/tools/find-header-logo.cjs` handles the headers the first
pass missed. A file is saved from the bytes the visible page itself received. When a site refuses a
second request for the same file (the Stellantis sites and volvocars.com answer 403), nothing is
retried around it. No cookie banner was clicked and no form was filled. The rule was the mark the
maker shows in its own header. Vector was preferred over raster. Every raster is the file the site
serves, never upscaled.

Sizing is the approved rule: the same visual area of 30 × 30 CSS px, at most 56 × 32, measured from
the mark's own pixels. On a raster, at least 3 native pixels per CSS pixel holds on a 3x screen. All
rasters reach that except Fiat (2.7) and MAN (2.9), which are the largest files their sites serve.

## Treatments

- **as delivered**: the file has its own colour (Ford, Lexus, Honda, Abarth, Skywell, Elaris…).
- **light** (white file, drawn black with `filter: brightness(0)`, as Jeep, Audi and Mercedes-Benz
  are today): BYD, CUPRA, NIO, XPENG, Zeekr, DS, Lucid, Leapmotor, ORA, Maserati, Alpine, Mazda,
  Dongfeng, MAXUS.
- **multiply** (new): the maker serves its logo only as a raster on white. Lancia's header shows
  exactly this JPEG, and Subaru's is a WebP. `mix-blend-mode: multiply` makes the white take the
  colour of whatever is under it: the page, or the signal fill of an active search option.

## Edits to two files

- **Polestar** (`polestar.com/global`, header SVG): the root has `fill="none"` and the paths have no
  fill of their own, because the site paints them with CSS. As a file it draws nothing. Changed:
  `fill="none"` to `fill="#000000"` on the root.
- **Mitsubishi** (`mitsubishi-motors.gr/images/nav-logo-light.svg`, header): the red three diamonds
  with white MITSUBISHI MOTORS lettering under them, made for a black header. On our page the
  lettering is invisible, and in the slot it would be 3 px tall. Changed: the `viewBox` is cut to the
  diamonds (`16.2 0 42.3 36.8`). No path is touched.

As with Škoda's added `xmlns`, both edits go in LOGOS.md.

## Spellings

The fleet table and the search list show the make as its maker writes it. The table keeps Open EV
Data's spelling. Counts are case-sensitive, in the page's visible text, on the site named.

| Table | Shown | Site and counts |
|---|---|---|
| Opel / Vauxhall, Opel | Opel | opel.gr: Opel 35, OPEL 2, Vauxhall 0; opel.de: Opel 55 |
| Vinfast | VinFast | vinfastauto.com: VinFast 26; vinfastauto.eu: VinFast 12, VINFAST 6, Vinfast 0 |
| Maxus | MAXUS | saicmaxus.com: MAXUS 60, Maxus 2 |
| Voyah | VOYAH | voyah-global.com: VOYAH 2, Voyah 0 |
| Omoda | OMODA | omodajaecoo.gr: OMODA 39, Omoda 3 |
| Skoda, Mercedes, Mini | Škoda, Mercedes-Benz, MINI | approved 2026-12-23, unchanged |

The other makes already match their sites, for example XPENG 4 / XPeng 0, CUPRA 73 / Cupra 6,
SEAT 35 / Seat 0, Zeekr 16 / ZEEKR 5, Hongqi 12 / HONGQI 4, Skywell 18 / SKYWELL 0, Dongfeng 2.
All counts are in `survey/sites.json`.

## Not settled: questions for the owner

1. **Tesla.** tesla.com answers "Access Denied" to the visible browser too. The answer to the open
   Tesla question is still missing, so the slot stays empty.
2. **Sono and e.GO.** There is no logo, and none can be found. Sono Motors stopped the Sion in 2023,
   and sono-solar.com now sells solar products. e.GO Mobile has been insolvent since 2024, and
   e-go-mobile.com is now a gambling site. Proposal: no logo, the make's name only, as today.
3. **Fisker.** The company is in liquidation, but fiskerinc.com ("Under Maintenance") still serves its
   emblem SVG, which is shown here. Keep it or drop it?
4. **SsangYong.** The one SsangYong row (Korando e-Motion) shows the KGM logo, because the maker has
   been KG Mobility since 2023 and its sites redirect to kg-mobility.com. Is that right, or should the
   row have no logo?
5. **Thin wordmarks.** Volvo, Porsche and Lucid use only a wide wordmark in the header. At the equal
   area they are 3–4 px tall. Volvo also serves its iron mark (favicon SVG) as an alternative.
   Porsche's crest is not in any header we saw.
6. **Lockups with small text.** DS (emblem and DS AUTOMOBILES), MAXUS (SAIC MOTOR and MAXUS), ORA (with
   Chinese characters) and Hongqi show their header lockup as it is. Cropping MAXUS to its own half,
   as was done for Citroën, would leave about 2.7 px per CSS px.
7. **Fiat and MAN** are just under 3 px per CSS px. They are the largest files fiat.it, fiat.gr,
   fiat.com and man.eu serve. MAN's image server only pads the file when asked for more.
8. **Two edits and one new treatment**: Polestar's fill, Mitsubishi's crop and `multiply`.

On approval: the files go to `apps/web/public/logos/cars/`, CAR_LOGOS gets the sizes of
`bounds.json` (and the combobox copy), BRAND_NAMES gets the five spellings, LOGOS.md gets a row per
file with its sha256, and `logos.test.ts` and the evidence follow.
