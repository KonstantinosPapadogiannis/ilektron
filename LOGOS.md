# Logos and photos: provenance

Every file below is served from `apps/web/public/`. The network logos, the simple-icons car files and the photos were copied unchanged from the approved mockup (`design/mockup-approved/`) on 16/12/2026; their hashes match the mockup's own `LOGOS.md`. The makers' own car logos came later, on 23/12/2026, as recorded in their section.

Trademarks belong to their owners. A network logo appears only next to that network's real station data (ΜΥΦΑΗ). A car logo appears only next to that model's real specifications (Open EV Data). Neither implies a partnership, and the site has no "partners" section.

When the collector downloads `operator.logo` from ΜΥΦΑΗ (phase Φ1), those files are listed in `logos.json` and added here.

## Charging networks (`public/logos/networks/`)

| File | Network | Source (owner's official site) | sha256[:16] |
|---|---|---|---|
| blink.svg | Blink Charging | https://blinkcharging.com/_next/image?url=https%3A%2F%2Fa-us.storyblok.com%2Ff%2F1016941%2F100x40%2Fb1baedd4f2%2Fblink-white-logo.svg%2Fm%2F&w=1920&q=75 | dd3afb2052904d02 |
| chargeplus.png | Charge Plus | https://chargeplus.gr/wp-content/uploads/2020/08/logo-chargePlus-small.png | 9a9470b143957694 |
| chargespot.svg | ChargeSpot | inline SVG from the header of chargespot.gr (captured with Playwright) | 17960825544b0f5d |
| deiblue.svg | ΔΕΗ blue | https://deiblue-cdn.deiblue.gr/deiblue-media/media/cwidzn5t/dei-blue.svg | c2a8086878a3ab2d |
| eko.png | ΕΚΟ (HELLENiQ ENERGY) | https://www.eko.gr/wp-content/uploads/2025/03/EKO_Logo_Secondary_RedBlue_sRGB-1536x309.png | dc116903424720e3 |
| electrip.svg | Electrip | https://cdn.prod.website-files.com/6880eaa3a9f6d9b028dafa71/688c89c905b526050aa1b217_electrip-logo.svg | 441c559cc030ea4c |
| evloader.png | EV Loader | https://evloader.com/wp-content/uploads/2025/06/loader_logo2_url_outlines-copy_square_canvas_copy.png | 3690071fbc5b92f7 |
| evziiin.png | EVziiin | https://www.evziiin.com/wp-content/uploads/2025/04/%CE%B5%CE%B9%CE%BA%CF%8C%CE%BD%CE%B1_Viber_2025-06-11_14-42-27-069-300x84.png | b5bcf7653ca65ca9 |
| fortizo.webp | Fortizo | https://fortizo.eu/assets/logo-el.webp | 4cde80c8d0479827 |
| joltie.svg | Joltie | https://joltie.eu/wp-content/uploads/2026/05/JOLTIE_Logo.svg | eca5aa486eaa3434 |
| lidl.svg | Lidl Hellas | https://www.lidl-hellas.gr/static/assets/lidl-onlineshop-hellas-271731.svg | 1479345985468358 |
| nrg.svg | NRG incharge | https://www.incharge.gr/wp-content/uploads/2025/11/newLogoSVG.svg | b4812c198e9ae891 |

`blink.svg`, `deiblue.svg`, `electrip.svg` and `evziiin.png` are light-on-dark originals; the UI renders them with `filter: brightness(0)` so they read on white.

Where they appear: in the charging slip (`#plan`), next to the station that network runs, and in the networks table (`#networks`), next to that network's station count, stations with DC and top power from ΜΥΦΑΗ. The logo's alt text is the network's name. A network without a file here is shown by name.

## Car makes (`public/logos/cars/`)

### The makers' own files

Fetched 2026-12-23 from each maker's own site: a logo file the site serves, or the header SVG as the page draws it. They are kept byte for byte as delivered, with two exceptions. (a) The Škoda SVG lacked `xmlns`, without which an SVG file does not render as an image, and that attribute was added. (b) Citroën publishes its emblem only above its name, so the emblem is cut from that file (below). The mockup that chose them, with every source and measurement, is `design/mockup-car-logos/` (approved 2026-12-23, variant B).

How the fleet table draws them (`apps/web/src/lib/logos.ts`, `CAR_LOGOS`):

- **White, drawn black.** Published for dark headers; rendered with `filter: brightness(0)`, as the light network logos are.
- **Drawn in the maker's colour.** An SVG filter keeps the file's shape (its alpha) and fills it with the colour, so the file itself is unchanged. (1) Hyundai: the fill of the colour lockup on the Hyundai newsroom, https://www.hyundai.news/newsroom/etc.clientlibs/newsroom/clientlibs/main/resources/img/logo.svg (`fill="#002C5F"`). (2) Škoda: the colour skoda-auto.com paints its header wordmark, `rgb(14, 58, 47)`.
- **Size.** Every mark is shown at the same visual area, about 30 × 30 CSS px and at most 56 × 32, in a 56 px slot. The box of each file is measured from its pixels by `design/tools/logo-bounds.cjs`.

| File | Make | Source (maker's official site) | Drawn | sha256[:16] |
|---|---|---|---|---|
| audi.svg | Audi | https://static.audi.com/assets/images/frontend/Audi_Rings_wh-RGB-5SRAGCO4.svg | white, drawn black | 0dbd99e789070a2c |
| bmw.svg | BMW | https://www.bmwgroup.com/etc.clientlibs/grpw-web/clientlibs/grpw-base/resources/images/logo/BMW_light.svg | as delivered | 8cd81000c450d260 |
| citroen.png | Citroën | the emblem, cut from https://www.citroen.com/content/dam/citroen/master/b2c/home/logo/logo858x558.PNG (b) | as delivered | fa3b5490760d7e21 |
| dacia.png | Dacia | https://www.dacia.gr/images/apple-touch-icon.png | as delivered | b570938e998e387d |
| hyundai.svg | Hyundai | https://www.hyundai.com/etc.clientlibs/hyundai-wwn3/clientlibs/main/resources/img/hyundai-logo.svg | white, drawn `#002C5F` (1) | 9e4c90927a1269b0 |
| jeep.png | Jeep | https://www.jeep.gr/content/dam/jeep-ee/master/logo-jeep.png | white, drawn black | 573d01beb1decb68 |
| kia.svg | Kia | inline SVG from the header of worldwide.kia.com/en (saved with Playwright) | as delivered | 9aef4f416e606fcc |
| mercedes.svg | Mercedes-Benz | https://www.mercedes-benz.com/logos/mb-star-white.svg | white, drawn black | be9f132184cf1164 |
| mg.svg | MG | inline SVG from the header of mgmotor.eu (saved with Playwright) | as delivered (no colour of its own: black) | 29ffb5602bb1e27a |
| mini.svg | MINI | https://www.mini.com/etc.clientlibs/settings/wcm/designs/minidigital-white/images/logo/resources/mini-logo.svg | as delivered | ea346222466008d7 |
| peugeot.png | Peugeot | https://www.peugeot.com/etc/designs/peugeot/favicon.png | as delivered | 35c22e1f0cbb11da |
| renault.svg | Renault | inline SVG from the header of renault.gr (saved with Playwright) | as delivered (no colour of its own: black) | 62a4626a9a83fd1d |
| skoda.svg | Škoda | inline SVG from the header of skoda-auto.com, the same on skoda.gr (saved with Playwright; `xmlns` added) | no colour of its own, drawn `#0E3A2F` (2) | 340ccd0aac02bd19 |
| smart.svg | smart | https://gd-gr.smart.com/__app__/website/005507f/assets/favicon-light.svg | as delivered | eb1835bae8448e5f |
| toyota.svg | Toyota | inline SVG from the header of toyota.gr (saved with Playwright) | as delivered (no colour of its own: black) | eba5cdfae0572f31 |
| volkswagen.png | Volkswagen | https://www.volkswagen.de/etc.clientlibs/clientlibs/vwa-ngw18/ngw18-frontend/apps/resources/statics/favicons/apple-touch-icon.png | as delivered | d897ec2534af9d26 |

(b) Citroën, fetched 2026-12-23. citroen.gr, where the first file came from, and the other country sites now answer 403; the block was not worked around. citroen.com serves the same file (the same pixels; only its `pHYs` chunk differs, sha256[:16] `9ff723dc97422907`): the emblem over the name, 858 × 558. No file with the emblem alone is published, and the site's favicons are the same lockup. `citroen.png` is the emblem cut from it along the edge of its transparent pixels, above the name: 318 × 394 from (270, 19), its pixels unchanged (`compare -metric AE` 0 against that region). The mockup that chose it is `design/mockup-fleet-1b/` (approved 2026-12-23).

```sh
convert logo858x558.PNG -crop 858x445+0+0 +repage -trim +repage \
  -define png:exclude-chunks=date,time,pHYs citroen.png
```

### simple-icons files

Source: simple-icons (`https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/<slug>.svg`). The SVG data is CC0; the marks belong to the manufacturers. Drawn as delivered, in black.

- Tesla and Volvo: tesla.com and volvocars.com answer 403 to automated requests, so their official files must be supplied by hand (press kits). The block was not worked around.
- Opel, Polestar, Nissan, Ford and Fiat have no model in the fleet table today, so their official files were not fetched.

| File | sha256[:16] |
|---|---|
| fiat.svg | 73801d77295b1e30 |
| ford.svg | 933a0ad57caec864 |
| nissan.svg | 97980fa3135dfeff |
| opel.svg | ce74d329dfd29a97 |
| polestar.svg | 543ac583c8f61131 |
| tesla.svg | 4b94d9eaf23849d6 |
| volvo.svg | 3323cdf4d0f8aabe |

Missing, because simple-icons does not carry them: BYD, Cupra, Lexus, XPeng, NIO, Leapmotor. They must come from each maker's official press kit before use; until then those models show no logo.

## Photos (`public/img/`)

Unsplash License (https://unsplash.com/license). Downloaded from `https://images.unsplash.com/photo-<id>?w=<width>&q=78&fm=jpg&fit=crop`.

Open item: the photographers' names were not recorded. They must be filled in from each photo's page on unsplash.com before the "Sources" page ships.

| File | Unsplash photo id | Width | sha256[:16] |
|---|---|---|---|
| handover-charger.jpg | 1671785291804-5e1286d29049 | 1200 | 4e43237832b89477 |
| airport-rental.jpg | 1772465877912-08f178bd07f6 | 1800 | f1c3dc2caf7a19eb |
| piraeus.jpg | 1663617834530-4e778aa80b97 | 2000 | 2939d6591319753b |
| driver-id4.jpg | 1671785120538-c24cbe823ccc | 1600 | f69012b6ae95db92 |
| athens-taxi.jpg | 1722870799859-0b34258b53e1 | 1200 | 6da2592f8bc93b16 |
