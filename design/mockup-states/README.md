# Loading and failure states of the home page

A mockup of the states the live page shows before, or instead of, its data: the hero,
the planner and the charging slip with its map. It sits on the approved mockup's
`styles.css` and adds only `states.css`. Drafted 2026-12-17.

| `?state=` | When | File |
|---|---|---|
| `lists` | handover points and vehicles are on their way | `states-lists-1440.png`, `states-lists-390.png` |
| `plan` | point and car chosen, `/handover/plan` is on its way | `states-plan-1440.png`, `states-plan-390.png` |
| `failed` | the points or vehicles did not load | `states-failed-1440.png`, `states-failed-390.png` |

## What the reference sites do

Screenshots on 2026-12-17 of each site's charger map, early (before data), settled, and
with every XHR/fetch blocked to force a failure.

- **Zap-Map.** A grey box with a spinner. With the requests blocked, the spinner turns
  for ever. Nobody is told that the map will not come.
- **A Better Routeplanner.** A white page until the planner card and the map arrive.
  Blocked, the page stays white.
- **Electroverse (Octopus).** The shell comes first: navigation, search, filters and map
  controls. The map area stays an empty fill until tiles arrive, and blocked it stays
  empty with no message.
- **ΔΕΗ blue.** The hero is a carousel. The map slide with the station pins exists only
  once the data is there. Blocked, the carousel shows its photo slides and nothing looks
  broken.
- **Fastned.** The station map is Google Maps behind consent. Without consent the map
  box says in one sentence why it is empty and offers one button, «Cookie preferences».
  It is the only honest empty state in the set.
- Ionity's locations URL returned its 404 page and Monta showed a cookie wall over a dark
  hero; neither had a state to learn from.

What follows for Ilektron:

1. **Shell and basemap first, always.** The page is never a white or grey box. The map
   draws from our own tiles (ADR 0003), so it is there even when the API is down.
2. **Hide data-only decoration until the data is there** (ΔΕΗ blue). The hero sticker
   carries a live number, so it appears only with `/stations/summary` and never shows an
   error.
3. **Never wait for ever** (Zap-Map, Electroverse). A failed request ends the motion
   and says so once, in the place that needs the data, with one action.
4. **Say why, then what to do** (Fastned). The failure text names what did not load and
   what that blocks, then «Ξαναδοκιμάστε».
5. **Placeholders keep the layout of what they stand for**, so nothing jumps when the
   data lands.

## The states

- **Planner.** While the lists load, the selects are disabled and `aria-busy`, read
  «Φορτώνουν τα σημεία…» / «Φορτώνουν τα μοντέλα…» in kerb grey and carry the same sweep as
  the slip rows. If they fail, the selects turn into dashed blanks reading «Δεν
  φορτώθηκαν», and the planner gets one message under a dashed rule: a red mark, the
  bold red line «Δεν φορτώθηκαν τα σημεία παράδοσης και τα μοντέλα.», why it matters,
  and «Ξαναδοκιμάστε». «Βρες φορτιστή» is a flat grey disabled button until it can work;
  while a plan is computing it stays yellow with a spinner and reads «Υπολογίζουμε».
- **Slip stub.** A printed form before anyone writes on it: dotted blanks under each
  label, breathing while the lists load and still when they failed. While a plan
  computes, car, point and charge are already known and ink in; energy and range are
  shimmer bars.
- **Slip list.** Four ghost rows in the real columns (rank, network, name, meta, tags,
  minutes) fading down the list. They sweep while loading. Failed, they stop and
  become dashed outlines, and above them: «Το φύλλο είναι ακόμη κενό.», what fills it,
  and «Ξαναδοκιμάστε».
- **Map.** Protomaps `white` flavour with the sea tinted `#d5e1e7` and the `landcover`
  layer dropped (it is ESA WorldCover, CC BY, not OSM). Before any point is known the
  camera frames Attica. While a plan computes, the handover point is a yellow diamond
  inside a dashed 15 km ring labelled «15 χλμ.». Our own «© OpenStreetMap» credit sits
  bottom right; MapLibre's attribution control is hidden.

## Running it

The mockup imports MapLibre and the Protomaps style as ES modules from `design/vendor/`
(git-ignored) and reads tiles from the extract in `data/tiles/` (`make tiles`).

```sh
design/mockup-states/fetch-vendor.sh                  # maplibre-gl 6.22.0, @protomaps/basemaps 5.7.2
pmtiles serve data/tiles --port=8750 --interface=127.0.0.1 --cors='*' \
  --public-url=http://127.0.0.1:8750                 # TileJSON at /greece.json
cd design && python3 -m http.server 8751 --bind 127.0.0.1
# open http://127.0.0.1:8751/mockup-states/?state=lists   (or plan, failed; &flavor=light|grayscale)
node design/tools/shot-states.cjs <outdir>            # the six PNGs
```

Glyphs and sprites come from protomaps.github.io here; the app self-hosts them.
