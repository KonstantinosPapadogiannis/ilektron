# Fleet fixes (step 1b)

Three fixes to the fleet table that Κωνσταντίνος chose on 23/12/2026, after seeing the makers'
logos live (`docs/evidence/f4-car-logos/`). Drafted 2026-12-23 on the live home page behind
Caddy (:8740), with every model listed, by `design/tools/shot-fleet-1b.cjs`. Nothing in
`apps/web` changes until it is approved.

| File | What |
|---|---|
| `fleet-<w>-today-fleet.png`, `fleet-<w>-after-fleet.png` | the section, today and after, at 1440 and 390 |
| `fleet-<w>-today-rows.png`, `fleet-<w>-after-rows.png` | the four rows that change (Citroën, Škoda, Mercedes-Benz, MINI), at 2x |
| `fleet-<w>-today-credit.png`, `fleet-<w>-after-credit.png` | the map's corner with the OpenStreetMap credit, at 2x (question 2) |
| `citroen.png` | the emblem, cropped from Citroën's file |

Between today and after, `compare -metric AE` finds 1,084 pixels different at each width, all
inside the Citroën logo (32 × 32) and the three make names. Nothing else moves.

## 1. Citroën: the emblem alone

Today's file is the lockup, with the emblem over the name. At the fleet's size the letters are
3.1 px tall and cannot be read.

**What Citroën's sites offer** (checked 2026-12-23):

- citroen.gr now answers 403, as do citroen.fr, .co.uk, .de, .it, .es and Stellantis' media
  and brand pages. The block was not worked around.
- citroen.com answers. Its header draws `logo858x558.PNG`, the same lockup. Its pixels are
  identical to the citroen.gr file we serve (AE 0), and only a `pHYs` chunk differs. Its touch
  icon (`favicon.png`, 180 × 180) and `favicon.ico` are the lockup too, and no stylesheet holds
  the emblem.

So no file with the emblem alone is published. `citroen.png` here is cut from citroen.com's file
along the edge of its transparent pixels, above the name. The pixels are the maker's, unchanged:
318 × 394 from (270, 19), AE 0 against that region of the source.

```sh
convert logo858x558.PNG -crop 858x445+0+0 +repage -trim +repage \
  -define png:exclude-chunks=date,time,pHYs citroen.png   # sha256 fa3b5490760d7e21…
```

`node design/tools/logo-bounds.cjs --keys=citroen=design/mockup-fleet-1b/citroen.png` measures
it: aspect 0.807. At the fleet's common area that would be 27 × 33.4, so the 32 px height cap
applies, as it does for Renault. The emblem is shown at 25.8 × 32 in a 26 × 32 box. Today the
lockup's box is 49 × 31.5.

## 2. Makes as their makers write them

Open EV Data writes `Skoda`, `Mercedes` and `Mini`. The page will show **Škoda**,
**Mercedes-Benz** and **MINI**. smart stays lowercase, as smart writes it. The other 15 makes
of the fleet are already written as their makers write them.

The database keeps the source's spelling. The page maps the names through one table in
`apps/web`. The same table also serves the planner's list, the slip and the step 2 search.

## 3. The model names' buttons (21 px tall)

WCAG 2.2 2.5.8 (AA) allows a target under 24 × 24 if a 24 px circle centred on it touches
no other target, and no other undersized target's circle. `design/tools/audit.cjs` now measures
this for every undersized control:

- All 12 model-name buttons of the folded list pass at both widths.
- The nearest other target is at least 44.3 px from a button's circle at 1440, and 103 px at
  390.
- axe-core 4.14.1's own `target-size` rule, run with all 23 models listed, finds no violation:
  67 nodes pass at 1440 and 61 at 390.

So the buttons stay as they are, and the rows match `design/reference-*.png` as before.

The same measurement found one target that fails: the map's **© OpenStreetMap** credit,
107 × 15. It sits on the map, which takes clicks and drags, so its circle overlaps the map. axe
does not see the map as a target, since a canvas has no widget role. "After" shows it as a 24 px
tall target, which makes it 2 px taller than today's 22 px strip (`*-credit.png`).

## Decision (23/12/2026)

Both questions answered yes: the cropped file, recorded in `LOGOS.md`, and the OpenStreetMap
credit at 24 px. Now on the live page (`docs/evidence/f4-fleet-fixes/`).

## Questions (as asked)

1. Citroën: the cropped file above, recorded in `LOGOS.md` with the source's URL and both
   hashes? The other option keeps the 45 kB file byte for byte and crops it on the page, which
   needs a wrapper around the `<img>`.
2. The OpenStreetMap credit: make it 24 px tall, as in "after"?

## Running it

```sh
cd design/mockup-fleet-1b
for w in 1440 390; do for v in today after; do
  node ../tools/shot-fleet-1b.cjs $w fleet-$w-$v --variant=$v
done; done
```
