# Logos and photos: provenance

Every file below is served from `apps/web/public/`. The network logos and the photos were copied unchanged from the approved mockup (`design/mockup-approved/`) on 16/12/2026; their hashes match the mockup's own `LOGOS.md`. The car logos are the makers' own files, fetched on 23 and 24/12/2026, as recorded in their section.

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

Every make in the vehicles table has its maker's own file, except Sono and e.GO Mobile (below). The first 16 were fetched on 2026-12-23 and chosen in `design/mockup-car-logos/` (approved 2026-12-23, variant B; Citroën's emblem in `design/mockup-fleet-1b/`). The other 46 were fetched on 2026-12-24 and chosen in `design/mockup-car-logos-all/`, settled with the owner the same day; its `logos.json` records each file's source, page and notes, and its `README.md` the decisions.

Each maker's own site was opened in a visible browser (Playwright, headed). A file is one the site serves, downloaded byte for byte in that browser's own session; or, marked (p), the bytes the visible page itself received; or the header SVG as the page draws it. A refusal was not worked around: tesla.com answers "Access Denied" and shop.tesla.com and ir.tesla.com 403; citroen.gr and the other Citroën country sites answer 403; volvocars.com's PNG favicons and lancia.com's touch and android icons answer 403. No cookie banner was clicked, no form filled, and no raster upscaled.

The files are kept byte for byte as delivered, with five exceptions:

- (a) Škoda: the SVG lacked `xmlns`, without which an SVG file does not render as an image; the attribute was added.
- (b) Citroën publishes its emblem only above its name, so the emblem is cut from that file (below).
- (c) MAXUS: the header file is the SAIC MOTOR | MAXUS lockup, 316 × 128. `maxus.png` is MAXUS's own half, x 158 to 316 (158 × 128), its pixels unchanged (equal to that region of the header file), cut with Pillow: `Image.open("logo.png").crop((158, 0, 316, 128)).save("maxus.png")`.
- (d) Polestar: the header SVG's root has `fill="none"` and the paths no fill of their own, because the site paints them with CSS; as a file it draws nothing. The root's `fill="none"` was changed to `fill="#000000"`.
- (e) Mitsubishi: the header file is the red three diamonds over white MITSUBISHI MOTORS lettering, made for a black header. The `viewBox` was cut to the diamonds (`16.2 0 42.3 36.8`); no path was touched.

No logo: Sono (Sono Motors stopped the Sion in 2023, and sono-solar.com sells solar products) and e.GO Mobile (insolvent since 2024; e-go-mobile.com is now a gambling site). Their models show the make's name alone.

How the fleet table and the planner's search draw them (`apps/web/src/lib/logos.ts`, `CAR_LOGOS`):

- **As delivered.** The file has its own colour, or is black.
- **White, drawn black.** Published for dark headers, or coloured by the page (Tesla's `currentColor`) or by the reader's colour scheme (Volvo's favicon turns white under `prefers-color-scheme: dark`). Rendered with `filter: brightness(0)`, as the light network logos are, so each looks the same on every screen.
- **On white, multiplied.** A mark on opaque white (a touch icon, a favicon, a JPEG served as WebP). Rendered with `mix-blend-mode: multiply`, so the white takes the colour behind it: the page, or the signal fill of an active search option.
- **Drawn in the maker's colour.** An SVG filter keeps the file's shape (its alpha) and fills it with the colour, so the file itself is unchanged. (1) Hyundai: the fill of the colour lockup on the Hyundai newsroom, https://www.hyundai.news/newsroom/etc.clientlibs/newsroom/clientlibs/main/resources/img/logo.svg (`fill="#002C5F"`). (2) Škoda: the colour skoda-auto.com paints its header wordmark, `rgb(14, 58, 47)`.
- **Size.** Every mark is shown at the same visual area, about 30 × 30 CSS px and at most 56 × 32, in a 56 × 32 slot. The box of each file is measured from its pixels by `design/tools/logo-bounds.cjs`; where the file's own margin is wide the box is larger than the slot, and negative margins keep it to the slot (`slotMargin`). A wordmark that would be under 6.5 px tall in the slot gave way to the emblem its maker's own site serves: Lucid, Porsche, Volvo, Lancia, Leapmotor and Nissan. Every raster has at least 3 native pixels per CSS pixel except Fiat (2.7) and MAN (2.9), the largest files their sites serve.

| File | Make | Source (maker's official site) | Drawn | sha256[:16] |
|---|---|---|---|---|
| abarth.png | Abarth | https://www.abarth.gr/etc.clientlibs/abarth/clientlibs/clientlib-base/resources/images/header-home-button.png (p) | as delivered | 63a5153c1c0d818b |
| alfa.png | Alfa Romeo | https://www.alfaromeo.com/content/dam/alfa/cross/Logo-Alfa-144x120.png (p) | as delivered | e2aafca89f7b1968 |
| alpine.png | Alpine | https://www.alpinecars.com/assets/images/logo-june-2024.png | white, drawn black | b0e53cef867d7863 |
| audi.svg | Audi | https://static.audi.com/assets/images/frontend/Audi_Rings_wh-RGB-5SRAGCO4.svg | white, drawn black | 0dbd99e789070a2c |
| bmw.svg | BMW | https://www.bmwgroup.com/etc.clientlibs/grpw-web/clientlibs/grpw-base/resources/images/logo/BMW_light.svg | as delivered | 8cd81000c450d260 |
| byd.svg | BYD | inline SVG from the header of byd.com/eu (saved with Playwright) | white, drawn black | fb2cd129a0716a13 |
| cadillac.svg | Cadillac | https://www.cadillac.com/content/dam/cadillac/na/us/english/ux/share-nav-assets/cadillac-logo.svg (p) | as delivered | 07a1557d6abbbac8 |
| chevrolet.svg | Chevrolet | https://www.chevrolet.com/content/dam/chevrolet/na/us/english/index/favicon/chevrolet-favicon-180.svg | as delivered | 8d76de09866d93ed |
| citroen.png | Citroën | the emblem, cut from https://www.citroen.com/content/dam/citroen/master/b2c/home/logo/logo858x558.PNG (b) | as delivered | fa3b5490760d7e21 |
| cupra.svg | CUPRA | https://www.cupra.com/etc.clientlibs/cupra-website/components/clientlibs/resources/cupra-diagonal/icons/logo-cupra.svg | white, drawn black | eb34516390f20511 |
| dacia.png | Dacia | https://www.dacia.gr/images/apple-touch-icon.png | as delivered | b570938e998e387d |
| dongfeng.png | Dongfeng | https://www.dongfeng-global.com/images/common/nav-logo.png | white, drawn black | c9ff8250f3f24b1e |
| ds.png | DS | https://www.dsautomobiles.com/content/dam/ds/master/home/DS_D1_LogoMiniHeader_Desktop.png (p) | white, drawn black | 99b62dc5d959e7d3 |
| elaris.svg | Elaris | https://www.elaris.eu/build/assets/elaris-logo-yellow-6583add2.svg | as delivered | df7e30c1973d5475 |
| fiat.png | Fiat | https://www.fiat.it/content/dam/fiat2023/master/Logo-100x76.png (p); the largest file fiat.it, fiat.gr and fiat.com serve, 100 × 76 | as delivered | e08448054a2d80f5 |
| fisker.svg | Fisker | inline SVG from the header of fiskerinc.com (saved with Playwright); Fisker Inc. is in liquidation and the site shows "Under Maintenance" | as delivered | 636d688357c5a29a |
| ford.svg | Ford | https://www.ford.gr/content/dam/guxeu/global-shared/header/ford-logo_DSe_global_nav_Light.svg | as delivered | 9ed73cd8791085b9 |
| genesis.svg | Genesis | inline SVG from the header of genesis.com/worldwide/en (saved with Playwright) | as delivered | 538a1875c736e291 |
| gwm.png | GWM | https://www.gwm-global.com/dist/images/home-page/cc_logo-20250120.png | as delivered | 38593a2fef228d72 |
| honda.png | Honda | https://www.honda.de/content/dam/central/cars/generic/honda-logo/Honda-logo-no-badge_RED_RGB.png (p) | as delivered | 83e99d78528de8a5 |
| hongqi.png | Hongqi | https://www.hongqi-auto.com/images/common/logo.png | as delivered | 2f4b650f3ec25c5a |
| hyundai.svg | Hyundai | https://www.hyundai.com/etc.clientlibs/hyundai-wwn3/clientlibs/main/resources/img/hyundai-logo.svg | white, drawn `#002C5F` (1) | 9e4c90927a1269b0 |
| jaguar.svg | Jaguar | inline SVG from the header of jaguar.com/el-gr (saved with Playwright) | as delivered | 7371086083ca00c4 |
| jeep.png | Jeep | https://www.jeep.gr/content/dam/jeep-ee/master/logo-jeep.png | white, drawn black | 573d01beb1decb68 |
| kgm.svg | KGM | https://en.kg-mobility.com/images/cm/icons/icon-logo.svg | as delivered | 59a2f7a10a2866c0 |
| kia.svg | Kia | inline SVG from the header of worldwide.kia.com/en (saved with Playwright) | as delivered | 9aef4f416e606fcc |
| lancia.png | Lancia | https://www.lancia.com/content/dam/lancia2023/master/favicons/favicon.png (p): the site's favicon, the shield with the L | as delivered | 63f75323860444da |
| leapmotor.png | Leapmotor | https://www.leapmotor.net/icon.png?6b0f65bde82dda19 (p): the site's icon, the LP emblem | as delivered | 822232ae22a582d6 |
| lexus.svg | Lexus | inline SVG from the header of lexus.gr (saved with Playwright) | as delivered | 760be970419e6684 |
| lotus.svg | Lotus | inline SVG from the header of lotuscars.com/en-GR (saved with Playwright) | as delivered | 8d4d14809422f13e |
| lucid.svg | Lucid | inline SVG from the header of lucidmotors.com: the bear beside the wordmark (`aria-label="brand-bear"`, saved with Playwright) | white, drawn black | 4be7fe4555a3d60c |
| man.webp | MAN | https://media.man.eu/is/image/MAN/man_logo-1?wid=116&hei=66&fit=stretch&fmt=webp-alpha&qlt=60: the header file of man.eu/gr, 116 × 66; the image server only pads it when asked for more | as delivered | 2b69db83be677d1b |
| maserati.svg | Maserati | https://www.maserati.com/etc.clientlibs/maserati/clientlibs/clientlib-vendorRedesign/resources/img/trident_mobile_white.svg | white, drawn black | d617ee2ded8d3704 |
| maxus.png | MAXUS | MAXUS's own half of https://en.saicmaxus.com/pc/static/img/header/logo.png (c) | white, drawn black | f3f33e823b8fc680 |
| mazda.svg | Mazda | https://www.mazda.com/etc.clientlibs/mazda-com/clientlibs/clientlib-site/resources/images/icon/logo_mark_wh.svg (p) | white, drawn black | c9be4a5bfb8eba76 |
| mercedes.svg | Mercedes-Benz | https://www.mercedes-benz.com/logos/mb-star-white.svg | white, drawn black | be9f132184cf1164 |
| mg.svg | MG | inline SVG from the header of mgmotor.eu (saved with Playwright) | as delivered (no colour of its own: black) | 29ffb5602bb1e27a |
| mini.svg | MINI | https://www.mini.com/etc.clientlibs/settings/wcm/designs/minidigital-white/images/logo/resources/mini-logo.svg | as delivered | ea346222466008d7 |
| mitsubishi.svg | Mitsubishi | https://www.mitsubishi-motors.gr/images/nav-logo-light.svg (p), `viewBox` cut (e) | as delivered | 4b26ec938066b1c4 |
| nio.svg | NIO | https://cdn-udp-public.eu.nio.com/www-nio/cdn-static/mynio/nextjs/images/icons/nio-logo-white.svg | white, drawn black | 3a6a38e9bf1cafcd |
| nissan.png | Nissan | https://www.nissan.gr/etc/designs/nissan_next_v4/26.12.30.NISSAN-22/common-assets/img/favicon/favicon_152x152.png: the site's favicon, the emblem with NISSAN across it | on white, multiplied | 308ad4be298c596f |
| omoda.png | OMODA | https://www.omodajaecoo.gr/wp-content/uploads/2025/05/Group-33218.png | as delivered | 3f94d50c44f47081 |
| opel.svg | Opel | https://www.opel.com/content/dam/opel/master/footer/OPEL_EMBLEM_2023_VERTICAL_BLACK_RGB.svg (p) | as delivered | ef6483699f18087c |
| ora.png | ORA | https://www.gwm-global.com/dist/images/home-page/olol.png; only gwm-global.com serves it (gwm-global.com/ora.html is an error page) | white, drawn black | 534e1e90bea4b929 |
| peugeot.png | Peugeot | https://www.peugeot.com/etc/designs/peugeot/favicon.png | on white, multiplied | 35c22e1f0cbb11da |
| polestar.svg | Polestar | inline SVG from the header of polestar.com/global (saved with Playwright), fill set (d) | as delivered | 33efc01aeae3da59 |
| porsche.png | Porsche | https://cdn.ui.porsche.com/porsche-design-system/meta-icons/apple-touch-icon-180x180.bdf11cc.png: porsche.com's touch icon, the crest | on white, multiplied | 63cc20049201b0be |
| renault.svg | Renault | inline SVG from the header of renault.gr (saved with Playwright) | as delivered (no colour of its own: black) | 62a4626a9a83fd1d |
| seat.svg | SEAT | https://ds-assets.cupra.com/icons/seat/logo.svg: the file seat.com's header loads | as delivered | c41bce829ffe78c4 |
| skoda.svg | Škoda | inline SVG from the header of skoda-auto.com, the same on skoda.gr (saved with Playwright; `xmlns` added) | no colour of its own, drawn `#0E3A2F` (2) | 340ccd0aac02bd19 |
| skywell.svg | Skywell | https://skywell-uk.com/wp-content/uploads/2024/08/Skywell_Logo_Colour.svg (p) | as delivered | 615d5d7ec2b8045a |
| smart.svg | smart | https://gd-gr.smart.com/__app__/website/005507f/assets/favicon-light.svg | on white, multiplied | eb1835bae8448e5f |
| ssangyong.svg | SsangYong | the same file as kgm.svg: SsangYong is KGM since 2023, and its sites redirect to kg-mobility.com | as delivered | 59a2f7a10a2866c0 |
| subaru.webp | Subaru | https://www.subaru.de/hs-fs/hubfs/C%26BLogo_C-H_RGB.jpg?width=3401&height=919&name=C%26BLogo_C-H_RGB.jpg (p), served as WebP | on white, multiplied | 526de66ba04bdd43 |
| tesla.svg | Tesla | inline SVG from developer.tesla.com (`tds-icon-logo`, saved with Playwright); the same paths as the `tds-icon-logo` symbol on tesla.cn and service.tesla.com | `currentColor`, drawn black | d954abcbfd5ef468 |
| toyota.svg | Toyota | inline SVG from the header of toyota.gr (saved with Playwright) | as delivered (no colour of its own: black) | eba5cdfae0572f31 |
| vinfast.webp | VinFast | https://static-cms-prod.vinfastauto.com/statics/img/new-home-page/VinFast-logo-2026.png (p), served as WebP | as delivered | 289c560852f4eacd |
| volkswagen.png | Volkswagen | https://www.volkswagen.de/etc.clientlibs/clientlibs/vwa-ngw18/ngw18-frontend/apps/resources/statics/favicons/apple-touch-icon.png | on white, multiplied | d897ec2534af9d26 |
| volvo.svg | Volvo | https://www.volvocars.com/static/shared/images/favicons/favicon-16x16.v2.svg (p): the site's favicon, the iron mark with VOLVO across it | black, white under a dark colour scheme: drawn black | 77e842c3c8f673bf |
| voyah.png | VOYAH | the header PNG of voyah-global.com, embedded in the page as a data: URL (saved with Playwright) | as delivered | d8dc5406c0ec39c1 |
| xpeng.svg | XPENG | https://a-cdn.xpeng.com//website/_next/static/media/logo-white.be6f83f5.svg | white, drawn black | 664eafc0ddc4bbe9 |
| zeekr.svg | Zeekr | inline SVG from the header of zeekr.eu (saved with Playwright) | white, drawn black | ffa0c47b85d788b5 |

(b) Citroën, fetched 2026-12-23. citroen.gr, where the first file came from, and the other country sites now answer 403; the block was not worked around. citroen.com serves the same file (the same pixels; only its `pHYs` chunk differs, sha256[:16] `9ff723dc97422907`): the emblem over the name, 858 × 558. No file with the emblem alone is published, and the site's favicons are the same lockup. `citroen.png` is the emblem cut from it along the edge of its transparent pixels, above the name: 318 × 394 from (270, 19), its pixels unchanged (`compare -metric AE` 0 against that region). The mockup that chose it is `design/mockup-fleet-1b/` (approved 2026-12-23).

```sh
convert logo858x558.PNG -crop 858x445+0+0 +repage -trim +repage \
  -define png:exclude-chunks=date,time,pHYs citroen.png
```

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
