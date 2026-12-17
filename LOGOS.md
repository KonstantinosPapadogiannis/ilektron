# Logos and photos: provenance

Every file below is served from `apps/web/public/`. It was copied unchanged from the approved mockup (`design/mockup-approved/`) on 16/12/2026; the hashes match the mockup's own `LOGOS.md`.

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

Source: simple-icons (`https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/<slug>.svg`). The SVG data is CC0; the marks belong to the manufacturers.

Missing, because simple-icons does not carry them: BYD, Cupra, Lexus, XPeng, NIO, Leapmotor. They must come from each maker's official press kit before use; until then those models show no logo.

| File | sha256[:16] |
|---|---|
| audi.svg | daebead0fb61bc8c |
| bmw.svg | d2a396f98f388b06 |
| citroen.svg | 99a313e559f14eec |
| dacia.svg | 761cb03b30cead56 |
| fiat.svg | 73801d77295b1e30 |
| ford.svg | 933a0ad57caec864 |
| hyundai.svg | dcd2d6c20e7c4bc4 |
| jeep.svg | b06a5248c18bf0c0 |
| kia.svg | bbdeeab899331fc6 |
| mercedes.svg | 26417721062cb3dc |
| mg.svg | 51b79569d32c05fb |
| mini.svg | b6a2b61d674bf15e |
| nissan.svg | 97980fa3135dfeff |
| opel.svg | ce74d329dfd29a97 |
| peugeot.svg | 52eac20d95c79791 |
| polestar.svg | 543ac583c8f61131 |
| renault.svg | 59a8b5df584c85f6 |
| skoda.svg | 72ca42ed6cc6d393 |
| smart.svg | ae7c0c92c9ebd055 |
| tesla.svg | 4b94d9eaf23849d6 |
| toyota.svg | 70a20e8335255cff |
| volkswagen.svg | de8379968dc31340 |
| volvo.svg | 3323cdf4d0f8aabe |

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
