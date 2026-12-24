# Car logos and spellings for every make in the vehicles table (Task B)

A mockup, drafted 2026-12-24 for approval before anything in `apps/web` changed. The owner answered
its questions the same day (see the end of this file); this is the version built into `apps/web`.
The vehicles table holds 901 rows in 64 makes. Before Task B, 23 of them had a logo, 7 of those 23
from simple-icons. Now 62 makes have an official file from their maker's own site, and each make is
written as its maker writes it. Sono and e.GO Mobile have no logo, only their name.

| File | What |
|---|---|
| `logos-sheet-4k.png` | the whole sheet, 3840 px wide (1920 CSS px at 2x), from `index.html` |
| `fleet-crop.png` | part 1: every make as a fleet-table row, with a real model and the make's vehicle count |
| `search-crop.png` | part 2: every make as a planner-search option, at rest and active |
| `logos.json` | per make: file, treatment, source URL, page, edits, notes, the table's spellings, the spelling shown |
| `bounds.json` | `design/tools/logo-bounds.cjs --dir=design/mockup-car-logos-all`: the equal-area sizes |
| `survey/sites.json` | each site visited: final URL, HTTP status, title, case-sensitive spelling counts |
| `logos/` | the files, kept as delivered except for the three edits listed below |

Rebuild: `node design/tools/logo-bounds.cjs --dir=design/mockup-car-logos-all > design/mockup-car-logos-all/bounds.json`,
then `node design/tools/shot-car-logos-all.cjs`.

## How the files were found

Each maker's own site was opened in a visible browser (Playwright, headed, `DISPLAY=:0`) by
`design/tools/survey-makers.cjs`. It lists the logo candidates in the header, including inside
shadow roots, and the page's icons. `design/tools/find-header-logo.cjs` handles the headers the first
pass missed. A file is saved from the bytes the visible page itself received, or from a request in
the same browser session when the site answers it. When a site refuses (tesla.com answers "Access
Denied", shop.tesla.com and ir.tesla.com 403; the Stellantis sites and volvocars.com answer 403 to a
second request for some files), nothing is retried around it. No cookie banner was clicked and no
form was filled. The rule was the mark the maker shows in its own header. Vector was preferred over
raster. Every raster is the file the site serves, never upscaled.

Sizing is the approved rule: the same visual area of 30 × 30 CSS px, at most 56 × 32, measured from
the mark's own pixels. On a raster, at least 3 native pixels per CSS pixel holds on a 3x screen. All
rasters reach that except Fiat (2.7) and MAN (2.9), which are the largest files their sites serve.

**Short wordmarks** (decided 2026-12-24, the owner's answer 5): a wordmark that would be under
6.5 px tall in the fleet slot gives way to the maker's emblem, when the maker's own site serves one
(header, favicon or touch icon). That replaced Lucid (3.1 px), Porsche (3.9), Volvo (4.3), Lancia
(5.8), Leapmotor (6.0) and Nissan (6.3), which now measure about 30 × 30 like the rest. The shortest
marks left are OMODA and XPENG (6.8 px), Honda, Jaguar and Zeekr (6.9), CUPRA (7.2) and Škoda (7.5):
wordmarks that read at that size, and the emblem can replace them on request.

## Treatments

- **as delivered**: the file has its own colour (Ford, Lexus, Honda, Abarth, Skywell, Elaris…).
- **light** (drawn black with `filter: brightness(0)`, as Jeep, Audi and Mercedes-Benz are today):
  white files (BYD, CUPRA, NIO, XPENG, Zeekr, DS, Lucid, ORA, Maserati, Alpine, Mazda, Dongfeng,
  MAXUS), Tesla's T, whose fill is `currentColor`, and Volvo's favicon, which turns white under
  `prefers-color-scheme: dark`. Drawn black, each stays the same on every screen.
- **multiply**: the file is a mark on opaque white. `mix-blend-mode: multiply` makes the white take
  the colour of whatever is under it: the page, or the signal fill of an active search option.
  Subaru (WebP), Porsche and Nissan (their touch icon and favicon), and three files approved
  2026-12-23 that showed a white box on the signal fill: Peugeot and Volkswagen (touch icons) and
  smart (favicon SVG on a white disc). In the fleet table those three look as approved.

## Edits to three files

- **Polestar** (`polestar.com/global`, header SVG): the root has `fill="none"` and the paths have no
  fill of their own, because the site paints them with CSS. As a file it draws nothing. Changed:
  `fill="none"` to `fill="#000000"` on the root.
- **Mitsubishi** (`mitsubishi-motors.gr/images/nav-logo-light.svg`, header): the red three diamonds
  with white MITSUBISHI MOTORS lettering under them, made for a black header. On our page the
  lettering is invisible, and in the slot it would be 3 px tall. Changed: the `viewBox` is cut to the
  diamonds (`16.2 0 42.3 36.8`). No path is touched.
- **MAXUS** (`en.saicmaxus.com/pc/static/img/header/logo.png`, 316 × 128): the header file is the
  SAIC MOTOR | MAXUS lockup. Cut to MAXUS's own half, x 158 to 316 (158 × 128, pixels unchanged),
  as Citroën's emblem was cut from its file. The half is MAXUS's emblem over its wordmark and measures
  4.0 px per CSS px (the earlier estimate of 2.7 was for the wordmark letters alone).

As with Škoda's added `xmlns`, the edits go in LOGOS.md.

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

## Settled 2026-12-24: the owner's answers

1. **Tesla** must not stay without a logo. tesla.com answers "Access Denied" to the visible browser,
   and shop.tesla.com and ir.tesla.com answer 403. Tesla's own developer.tesla.com draws the T emblem
   inline (`tds-icon-logo`, viewBox 0 0 160 160), the same paths as the `tds-icon-logo` symbol on
   tesla.cn and service.tesla.com. That vector is the file, drawn black. It is the same mark as the
   image the owner pasted, which has no known source and is 151 × 136 px, too small for 3x.
2. **Sono and e.GO**: no logo, the make's name only. Sono Motors stopped the Sion in 2023 and
   sono-solar.com sells solar products; e.GO Mobile has been insolvent since 2024 and e-go-mobile.com
   is now a gambling site.
3. **Fisker**: kept, the emblem fiskerinc.com still serves.
4. **SsangYong**: the KGM logo, as shown (`ssangyong.svg` is the same file as `kgm.svg`).
5. **Short wordmarks**: left to us, "as long as the logos look professional". The rule above.
6. **Lockups**: DS, ORA and Hongqi stay as their headers show them; MAXUS is cut to its own half.
7. **Edits and treatments**: Polestar's fill, Mitsubishi's crop and `multiply`, approved.

Fiat and MAN stay just under 3 px per CSS px: they are the largest files fiat.it, fiat.gr, fiat.com
and man.eu serve, and MAN's image server only pads the file when asked for more.

In `apps/web`: the files are in `public/logos/cars/`, CAR_LOGOS has the sizes of `bounds.json` (and
the combobox copy has them too), BRAND_NAMES has the five spellings, and LOGOS.md has a row per file
with its sha256.
