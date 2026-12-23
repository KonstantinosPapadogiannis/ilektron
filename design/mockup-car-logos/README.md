# Official car logos in the fleet table

A mockup of the fleet section (`#fleet`) with each maker's own logo file in place of
today's simple-icons glyphs. Drafted 2026-12-23. It is the live home page behind Caddy
(:8740) with the 23 curated Open EV Data models, every row open. The logo files are
swapped on the wire and the CSS is added to the page by `design/tools/shot-car-logos.cjs`,
so nothing in `apps/web` changes until a variant is approved.

| Variant | What | Files |
|---|---|---|
| approved | the section in the approved reference (`design/reference-*-full.png`, cropped) | `reference-fleet-1440.png`, `reference-fleet-390.png` |
| today | the page as it is: simple-icons glyphs, black, in a 32 × 32 slot | `fleet-1440-today.png`, `fleet-390-today.png` |
| A | the official files in today's 32 × 32 slot | `fleet-1440-a.png`, `fleet-390-a.png` |
| B | the official files at one visual size (below), in a 56 px column | `fleet-1440-b.png`, `fleet-390-b.png` |

`logos-sheet.png` (from `index.html`) has one row per make: today's glyph, the official
file as delivered, A, B, the treatment, the source and the sha256. `logos.json` records
every file's source URL; `bounds.json` holds the measurements behind B.

## What the makers' sites offer

Each file comes from the maker's own site, fetched 2026-12-23: a logo file the site
serves, or the header SVG as the page draws it, saved from the page.

- **Downloaded files.** BMW (bmwgroup.com, `BMW_light.svg`), Volkswagen (volkswagen.de
  touch icon, the blue roundel), Hyundai (hyundai.com, the emblem in white), Peugeot
  (peugeot.com favicon, the black shield), Dacia (dacia.gr touch icon, the white Link
  emblem on khaki), Jeep (jeep.gr, white), Mercedes-Benz (mercedes-benz.com, the white
  star), Audi (audi.com, the white rings), MINI (mini.com, black), smart (smart.com
  Greece favicon), Citroën (citroen.gr, the emblem over the name).
- **Saved from the page.** Kia (worldwide.kia.com, fill `#05141F`), MG (mgmotor.eu),
  Škoda (skoda-auto.com, the same on skoda.gr), Renault (renault.gr) and Toyota
  (toyota.gr) put the logo inline in the header. The MG, Škoda, Renault and Toyota
  SVGs have no colour of their own: the site paints them (MG and Renault white on a dark
  header, Toyota `rgb(21, 21, 27)`, Škoda `rgb(14, 58, 47)`), and as a file they draw
  black. The Škoda one lacked `xmlns`, without which an SVG file does not render as an
  image; that attribute is the only change to any file.
- **Only white.** Jeep, Mercedes-Benz, Audi and the Hyundai emblem are published for dark
  headers. As with the network logos marked `light` in `LOGOS.md`, the file stays as
  delivered and the page draws it dark.
- **Not reachable.** tesla.com and volvocars.com answer 403 to automated requests. Their
  simple-icons glyphs stay until official files are supplied by hand; the block was not
  worked around.
- **Not on disk.** Škoda's winged arrow (the site header has only the wordmark), a
  Citroën emblem without the name, and the Dacia Link emblem on a white ground. The sites
  serve some of these as favicons; none is used here, see the questions below.

## What follows for us

1. **The maker's file, as delivered.** A change of colour is a display treatment in CSS,
   recorded in `LOGOS.md`, the same rule as for the network logos.
2. **Colour only where the maker uses it.** BMW, Volkswagen, Kia and Dacia keep their
   files' colours; white files are drawn black; Hyundai and Škoda can be drawn in their
   own colour (the Hyundai newsroom's colour lockup is filled `#002C5F`, Škoda's site
   paints its wordmark `#0E3A2F`) or black.
3. **One visual size, not one box.** In a 32 × 32 slot a wordmark shrinks to a line:
   Kia is 32 × 7.5 px and Škoda 32 × 4.3 px, while square emblems fill the slot. B gives
   every mark the same area instead, measured from the pixels rather than judged by eye.
4. **The make is always written out.** The logo stays decorative (`alt=""`) next to the
   make's name, in the row of its specs. No logo appears on its own, and there is no
   partners wall.

## Sizing (B)

`design/tools/logo-bounds.cjs` draws each file 800 px on its long side over white (white
files drawn black) and finds the box of the pixels that are not white: the share of the
file the mark fills, and the mark's aspect `a`. The mark is then shown at
`30·√a × 30/√a` CSS px, capped at 56 × 32 px, and the `<img>` box is that size divided
by the share, so the file's own margin is kept. Ink is the share of the mark's box that
is not white; it shows why the Peugeot shield and the Dacia tile still look heavier at
the same area.

| Make | File | Size | Mark share (w × h) | Aspect | Ink | Shown in B | `<img>` box in B |
|---|---|---|---|---|---|---|---|
| BMW | `bmw.svg` | 116 × 120 | 1.00 × 0.97 | 1.00 | 0.29 | 30 × 30 | 30 × 31 |
| Volkswagen | `volkswagen.png` | 180 × 180 | 0.99 × 0.99 | 1.00 | 0.38 | 30 × 30 | 30 × 30 |
| Kia | `kia.svg` | 128 × 30 | 1.00 × 1.00 | 4.25 | 0.50 | 56 × 13.2 | 56 × 13 |
| Hyundai | `hyundai.svg` | 74 × 38 | 1.00 × 1.00 | 1.95 | 0.44 | 41.9 × 21.5 | 42 × 21.5 |
| Peugeot | `peugeot.png` | 180 × 180 | 0.76 × 0.83 | 0.92 | 0.76 | 28.7 × 31.3 | 38 × 38 |
| MG | `mg.svg` | 32 × 32 | 1.00 × 0.99 | 1.00 | 0.42 | 30 × 30 | 30 × 30 |
| Škoda | `skoda.svg` | 120 × 16 | 1.00 × 1.00 | 7.50 | 0.50 | 56 × 7.5 | 56 × 7.5 |
| Renault | `renault.svg` | 66 × 86 | 0.99 × 1.00 | 0.76 | 0.35 | 24.3 × 32 | 24.5 × 32 |
| Dacia | `dacia.png` | 180 × 180 | 1.00 × 1.00 | 1.00 | 0.92 | 30 × 30 | 30 × 30 |
| Toyota | `toyota.svg` | 32 × 32 | 1.00 × 0.65 | 1.54 | 0.40 | 37.3 × 24.1 | 37.5 × 37.5 |
| Jeep | `jeep.png` | 174 × 69 | 1.00 × 1.00 | 2.52 | 0.47 | 47.6 × 18.9 | 47.5 × 19 |
| Mercedes-Benz | `mercedes.svg` | 29.35 × 28.35 | 0.97 × 1.00 | 1.00 | 0.27 | 30 × 30 | 31 × 30 |
| Audi | `audi.svg` | 289 × 100 | 1.00 × 1.00 | 2.89 | 0.42 | 51 × 17.6 | 51 × 17.5 |
| MINI | `mini.svg` | 39 × 18 | 1.00 × 0.95 | 2.28 | 0.24 | 45.3 × 19.9 | 45.5 × 21 |
| smart | `smart.svg` | 96 × 96 | 0.81 × 0.75 | 1.07 | 0.55 | 31.1 × 28.9 | 38.5 × 38.5 |
| Citroën | `citroen.png` | 858 × 558 | 0.62 × 0.94 | 1.02 | 0.20 | 30.4 × 29.6 | 49 × 31.5 |
| Tesla | today's `tesla.svg` | 24 × 24 | 1.00 × 1.00 | 1.00 | 0.26 | 30 × 30 | 30 × 30 |
| Volvo | today's `volvo.svg` | 24 × 24 | 1.00 × 1.00 | 1.00 | 0.27 | 30 × 30 | 30 × 30 |

The model column widens from 36 px to 56 px, so the make and model move 20 px right; the
row layout is otherwise the approved one, on desktop and on the phone.

## Decision (23/12/2026)

B, with the answers below, now on the live page (`docs/evidence/f4-car-logos/`):

1. B.
2. Hyundai and Škoda in their own colour.
3. Dacia keeps the khaki tile.
4. Citroën keeps the emblem over the name; no Škoda arrow. (Changed in step 1b: Citroën's
   emblem alone, see `design/mockup-fleet-1b/`.)
5. Tesla and Volvo keep the simple-icons glyphs until press-kit files are supplied by hand.

## Open questions (as asked)

1. A or B.
2. Hyundai and Škoda: their own colour, as in the mockup, or black like the rest.
3. Dacia: the khaki tile of the touch icon, as in the mockup, or the black wordmark from
   the dacia.gr header (`logos/dacia-wordmark.svg`).
4. Citroën: the emblem over the name, as in the mockup (its letters are 2.0 px tall in A
   and 3.1 px in B), or an emblem-only file, which would have to be fetched (the site's
   favicon). The same goes for Škoda's winged arrow.
5. Tesla and Volvo: official files supplied by hand (press kits), or today's glyphs.

## Running it

```sh
node design/tools/logo-bounds.cjs > design/mockup-car-logos/bounds.json
for w in 1440 390; do for v in today a b; do
  node design/tools/shot-car-logos.cjs $w design/mockup-car-logos/fleet-$w-$v.png --variant=$v
done; done
node design/tools/shot-car-logo-sheet.cjs          # writes index.html and logos-sheet.png
convert design/reference-desktop-full.png -crop 1320x2029+60+3332 +repage design/mockup-car-logos/reference-fleet-1440.png
convert design/reference-mobile-full.png -crop 390x2786+0+4733 +repage design/mockup-car-logos/reference-fleet-390.png
```

The shots need the dev stack behind Caddy on :8740. `index.html` opens straight from disk
and takes its fonts from `apps/web/node_modules` (after `npm ci`).
